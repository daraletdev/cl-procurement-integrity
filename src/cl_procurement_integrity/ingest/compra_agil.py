"""Compra Ágil API v2: quotation details and the stream of changed processes.

The detail of a quotation is the only public source for who quoted, how much and for
how long the process was open. The change listing is paged over short time windows:
the endpoint times out on long ones, so the window shrinks on a timeout and grows
back on success, and a cursor file records how far the stream has been read.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cl_procurement_integrity.ingest.api import (
    ApiClient,
    ApiError,
    FetchReport,
    PayloadStore,
    QuotaExhausted,
    Response,
    as_json,
    fetch_keys,
)

logger = logging.getLogger(__name__)

API = "compra_agil_v2"
BASE_URL = "https://api2.mercadopublico.cl"
DETAIL_SOURCE = "compra_agil_detail"
CHANGES_SOURCE = "compra_agil_changes"
CURSOR_NAME = "compra_agil_changes.json"

PAGE_SIZE = 50
MAX_WINDOW = timedelta(minutes=10)
MIN_WINDOW = timedelta(minutes=1)


def fetch_details(
    api: ApiClient,
    store: PayloadStore,
    ticket: str,
    codes: Iterable[str],
    *,
    refresh: bool = False,
    keep_going: Callable[[], bool] | None = None,
    workers: int = 1,
) -> FetchReport:
    """Store the detail of each quotation code (`NNNN-NN-COTYY`)."""
    return fetch_keys(
        api,
        store,
        codes,
        lambda code: (f"{BASE_URL}/v2/compra-agil/{code}", {}, {"ticket": ticket}),
        refresh=refresh,
        keep_going=keep_going,
        workers=workers,
    )


@dataclass(frozen=True)
class SyncReport:
    since: datetime
    reached: datetime
    windows: int
    pages: int
    stopped: str | None


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_cursor(path: Path) -> datetime | None:
    if not path.exists():
        return None
    return datetime.fromisoformat(json.loads(path.read_text(encoding="utf-8"))["cambio_desde"])


def _write_cursor(path: Path, moment: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"cambio_desde": _iso(moment)}), encoding="utf-8")


def sync_changes(
    api: ApiClient,
    store: PayloadStore,
    ticket: str,
    cursor_path: Path,
    *,
    since: datetime,
    until: datetime,
) -> SyncReport:
    """Store every page of processes changed in [`since`, `until`), window by window.

    The cursor moves only after a whole window is stored, so an interrupted run
    resumes at the start of the window it was reading.
    """
    start, window, windows, pages = since, MAX_WINDOW, 0, 0
    stopped: str | None = None
    while start < until:
        end = min(start + window, until)
        try:
            responses = list(_window_pages(api, ticket, start, end))
        except QuotaExhausted as error:
            stopped = f"quota: {error}"
            break
        except ApiError as error:
            if error.status == 504 and window > MIN_WINDOW:
                window = max(MIN_WINDOW, window / 2)
                continue
            stopped = f"error: {error}"
            break
        for number, response in enumerate(responses, start=1):
            store.add(f"{_iso(start)}/{_iso(end)}/{number}", response)
        store.flush()
        _write_cursor(cursor_path, end)
        start, windows, pages = end, windows + 1, pages + len(responses)
        window = min(MAX_WINDOW, window * 2)
    store.flush()
    return SyncReport(since, start, windows, pages, stopped)


def _window_pages(
    api: ApiClient, ticket: str, start: datetime, end: datetime
) -> Iterator[Response]:
    page, total = 1, 1
    while page <= total:
        response = api.get(
            f"{BASE_URL}/v2/compra-agil",
            params={
                "cambio_desde": _iso(start),
                "cambio_hasta": _iso(end),
                "tamano_pagina": PAGE_SIZE,
                "numero_pagina": page,
            },
            headers={"ticket": ticket},
        )
        yield response
        total = int(as_json(response)["payload"]["paginacion"]["total_paginas"])
        page += 1
