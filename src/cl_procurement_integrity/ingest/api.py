"""Shared plumbing for the Mercado Público APIs: quota, retries and raw payload storage.

Both APIs are rate limited per calendar day and ask for bulk loads at night. Every
request goes through a persisted daily budget, so a run stops cleanly before the
publisher's limit and the next run picks up where it left off. Responses are stored
untouched in bronze, append-only: a key fetched twice has two rows and the layer
above keeps the latest.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from time import sleep as _sleep
from typing import Any
from zoneinfo import ZoneInfo

import duckdb
import httpx
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from cl_procurement_integrity.sql import literal

logger = logging.getLogger(__name__)

SANTIAGO = ZoneInfo("America/Santiago")
# ChileCompra asks for bulk loads between 22:00 and 07:00, Chile time.
BULK_WINDOW_START_HOUR = 22
BULK_WINDOW_END_HOUR = 7

# A 429 asking to wait longer than this (seconds) means the daily quota is spent.
MAX_THROTTLE_WAIT = 300

Clock = Callable[[], datetime]


def now_utc() -> datetime:
    return datetime.now(UTC)


def in_bulk_window(moment: datetime) -> bool:
    hour = moment.astimezone(SANTIAGO).hour
    return hour >= BULK_WINDOW_START_HOUR or hour < BULK_WINDOW_END_HOUR


def _seconds(retry_after: str | None) -> float:
    try:
        return float(retry_after or 0)
    except ValueError:
        # An HTTP date instead of seconds: treat it as a long wait.
        return float("inf")


class QuotaExhausted(Exception):
    """The daily request budget is spent, locally or according to the API (HTTP 429)."""

    def __init__(self, message: str, retry_after: str | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class ApiError(Exception):
    """A request failed. Never carries the URL: the classic API takes the ticket in it."""

    def __init__(self, status: int | None, path: str) -> None:
        super().__init__(f"{status or 'transport error'} for {path}")
        self.status = status


class _Transient(ApiError):
    pass


class Budget:
    """Requests made per API and calendar day (Chile time), persisted across runs."""

    def __init__(self, path: Path, api: str, limit: int, *, clock: Clock = now_utc) -> None:
        self._path, self._api, self._limit, self._clock = path, api, limit, clock
        # Parallel requests share one counter file.
        self._lock = threading.Lock()

    def _day(self) -> str:
        return self._clock().astimezone(SANTIAGO).date().isoformat()

    def _read(self) -> dict[str, dict[str, int]]:
        if not self._path.exists():
            return {}
        loaded: dict[str, dict[str, int]] = json.loads(self._path.read_text(encoding="utf-8"))
        return loaded

    @property
    def used(self) -> int:
        return self._read().get(self._day(), {}).get(self._api, 0)

    @property
    def remaining(self) -> int:
        return max(0, self._limit - self.used)

    def _set(self, used: int) -> None:
        day = self._day()
        # Only today's counters are kept.
        counters = {day: {**self._read().get(day, {}), self._api: used}}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(counters), encoding="utf-8")

    def spend(self) -> None:
        with self._lock:
            used = self.used
            if used >= self._limit:
                raise QuotaExhausted(f"{self._api}: local budget of {self._limit} requests spent")
            self._set(used + 1)

    def exhaust(self) -> None:
        """Record that the API itself reported the quota as spent."""
        with self._lock:
            self._set(max(self._limit, self.used))


@dataclass(frozen=True)
class Response:
    status: int
    text: str


class ApiClient:
    """GET with a daily budget, retries on transient failures and no secrets in errors."""

    def __init__(
        self,
        client: httpx.Client,
        budget: Budget,
        *,
        attempts: int = 4,
        sleep: Callable[[float], None] = _sleep,
    ) -> None:
        self._client, self._budget, self._sleep = client, budget, sleep
        self._retrying = Retrying(
            retry=retry_if_exception_type(_Transient),
            stop=stop_after_attempt(attempts),
            wait=wait_exponential(multiplier=2, max=60),
            sleep=sleep,
            reraise=True,
        )

    @property
    def budget(self) -> Budget:
        return self._budget

    def get(
        self,
        url: str,
        *,
        params: dict[str, str | int] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Response:
        """The response for 200 and 404; raises for everything else."""
        path = httpx.URL(url).path
        try:
            result: Response = self._retrying(self._get_once, url, path, params, headers)
        except _Transient as error:
            if error.status == 429:
                raise QuotaExhausted(f"still rate limited for {path}") from None
            raise
        return result

    def _get_once(
        self,
        url: str,
        path: str,
        params: dict[str, str | int] | None,
        headers: dict[str, str] | None,
    ) -> Response:
        self._budget.spend()
        try:
            response = self._client.get(url, params=params, headers=headers)
        except httpx.TransportError:
            # The original error keeps the request, and with it the URL, attached.
            raise _Transient(None, path) from None
        if response.status_code == 429:
            retry_after = response.headers.get("retry-after")
            if _seconds(retry_after) > MAX_THROTTLE_WAIT:
                self._budget.exhaust()
                raise QuotaExhausted(f"429 for {path}", retry_after)
            # A 429 with no long wait attached is momentary throttling, seen on the
            # classic API between two ordinary requests.
            self._sleep(_seconds(retry_after))
            raise _Transient(429, path)
        if response.status_code >= 500:
            raise _Transient(response.status_code, path)
        if response.status_code not in (200, 404):
            raise ApiError(response.status_code, path)
        return Response(response.status_code, response.text)


@dataclass
class PayloadStore:
    """Raw API responses in bronze, one row per fetched key, in append-only batches."""

    root: Path
    source: str
    batch_size: int = 200
    clock: Clock = now_utc
    _buffer: list[tuple[str, int, str, str]] = field(default_factory=list, repr=False)

    @property
    def directory(self) -> Path:
        return self.root / self.source

    def stored_keys(self) -> set[str]:
        """Keys already stored, whatever their status."""
        if not any(self.directory.glob("fetched=*/*.parquet")):
            return set()
        pattern = literal(self.directory / "fetched=*" / "*.parquet")
        rows = duckdb.sql(f"select distinct key from read_parquet({pattern})").fetchall()
        return {str(row[0]) for row in rows}

    def add(self, key: str, response: Response) -> None:
        fetched_at = self.clock().isoformat(timespec="microseconds")
        self._buffer.append((key, response.status, response.text, fetched_at))
        if len(self._buffer) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        if not self._buffer:
            return
        moment = self.clock()
        partition = self.directory / f"fetched={moment.astimezone(SANTIAGO).date().isoformat()}"
        partition.mkdir(parents=True, exist_ok=True)
        target = partition / f"{moment.strftime('%Y%m%dT%H%M%S%f')}.parquet"
        staged = target.with_suffix(".tmp")
        con = duckdb.connect()
        try:
            con.execute(
                "create table batch (key varchar, status integer, payload varchar, "
                "fetched_at varchar)"
            )
            con.executemany("insert into batch values (?, ?, ?, ?)", self._buffer)
            con.execute(f"copy batch to {literal(staged)} (format parquet, compression zstd)")
        finally:
            con.close()
        staged.replace(target)
        self._buffer.clear()


@dataclass(frozen=True)
class FetchReport:
    requested: int
    fetched: int
    already_stored: int
    not_found: int
    stopped: str | None  # why the run ended early, if it did


Request = Callable[[str], tuple[str, dict[str, str | int], dict[str, str]]]


def fetch_keys(
    api: ApiClient,
    store: PayloadStore,
    keys: Iterable[str],
    request: Request,
    *,
    refresh: bool = False,
    keep_going: Callable[[], bool] | None = None,
    workers: int = 1,
) -> FetchReport:
    """Fetch one payload per key, skipping keys already stored. Stops cleanly on quota.

    `keep_going` is asked before every round of `workers` simultaneous requests: a bulk
    load passes the night window, so a run that started inside it does not carry on
    into the day.
    """
    wanted = list(dict.fromkeys(keys))
    stored = set() if refresh else store.stored_keys()
    pending = [key for key in wanted if key not in stored]
    fetched = not_found = 0
    stopped: str | None = None

    def get(key: str) -> Response | ApiError | QuotaExhausted:
        url, params, headers = request(key)
        try:
            return api.get(url, params=params, headers=headers)
        except (ApiError, QuotaExhausted) as error:
            return error

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0, len(pending), workers):
                if keep_going is not None and not keep_going():
                    stopped = "window: the bulk-load window closed"
                    break
                batch = pending[start : start + workers]
                for key, result in zip(batch, pool.map(get, batch), strict=True):
                    if isinstance(result, QuotaExhausted):
                        stopped = f"quota: {result}"
                    elif isinstance(result, ApiError):
                        # One bad key must not end a long night run; it stays pending.
                        logger.warning("%s: %s", key, result)
                    else:
                        store.add(key, result)
                        fetched += 1
                        not_found += result.status == 404
                if stopped:
                    break
    finally:
        store.flush()
    return FetchReport(len(wanted), fetched, len(wanted) - len(pending), not_found, stopped)


def as_json(response: Response) -> Any:
    return json.loads(response.text)
