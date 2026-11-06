import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import httpx
import pytest

from cl_procurement_integrity.ingest import classic, compra_agil
from cl_procurement_integrity.ingest.api import (
    ApiClient,
    ApiError,
    Budget,
    PayloadStore,
    QuotaExhausted,
    in_bulk_window,
)

NOW = datetime(2026, 10, 12, 2, 0, tzinfo=UTC)  # 23:00 on the 11th in Chile
TICKET = "SECRET-TICKET"


def _api(
    handler: httpx.MockTransport | None, tmp_path: Path, *, limit: int = 100, api: str = "test"
) -> ApiClient:
    client = httpx.Client(transport=handler)
    budget = Budget(tmp_path / "state" / "quota.json", api, limit, clock=lambda: NOW)
    return ApiClient(client, budget, sleep=lambda _: None)


def _store(tmp_path: Path, source: str = "payloads") -> PayloadStore:
    return PayloadStore(tmp_path / "bronze", source, batch_size=2)


def _stored(store: PayloadStore) -> list[tuple[str, int]]:
    pattern = store.directory / "fetched=*" / "*.parquet"
    return duckdb.sql(f"select key, status from '{pattern}' order by key").fetchall()


def test_bulk_window_is_night_in_chile() -> None:
    assert in_bulk_window(datetime(2026, 10, 12, 1, 30, tzinfo=UTC))  # 22:30
    assert in_bulk_window(datetime(2026, 10, 12, 9, 59, tzinfo=UTC))  # 06:59
    assert not in_bulk_window(datetime(2026, 10, 12, 10, 0, tzinfo=UTC))  # 07:00
    assert not in_bulk_window(datetime(2026, 10, 11, 23, 0, tzinfo=UTC))  # 20:00


def test_budget_persists_and_resets_each_chilean_day(tmp_path: Path) -> None:
    path = tmp_path / "quota.json"
    moment = [NOW]
    budget = Budget(path, "test", 2, clock=lambda: moment[0])

    budget.spend()
    budget.spend()

    assert Budget(path, "test", 2, clock=lambda: moment[0]).remaining == 0
    with pytest.raises(QuotaExhausted):
        budget.spend()
    moment[0] = NOW + timedelta(hours=2)  # 01:00 the next day in Chile
    assert budget.remaining == 2


def test_client_retries_server_errors_and_counts_every_attempt(tmp_path: Path) -> None:
    statuses = iter([504, 500, 200])
    api = _api(httpx.MockTransport(lambda _: httpx.Response(next(statuses), text="ok")), tmp_path)

    response = api.get("https://example.test/v2/thing")

    assert (response.status, response.text) == (200, "ok")
    assert api.budget.used == 3


def test_rate_limit_stops_without_retrying_and_spends_the_budget(tmp_path: Path) -> None:
    handler = httpx.MockTransport(lambda _: httpx.Response(429, headers={"Retry-After": "3600"}))
    api = _api(handler, tmp_path)

    with pytest.raises(QuotaExhausted) as raised:
        api.get("https://example.test/v2/thing")

    assert raised.value.retry_after == "3600"
    assert api.budget.remaining == 0


def test_momentary_throttling_is_retried_and_leaves_the_budget_alone(tmp_path: Path) -> None:
    statuses = iter([429, 200])
    api = _api(httpx.MockTransport(lambda _: httpx.Response(next(statuses), text="ok")), tmp_path)

    assert api.get("https://example.test/v2/thing").status == 200
    assert api.budget.used == 2


def test_persistent_throttling_stops_the_run_without_spending_the_day(tmp_path: Path) -> None:
    api = _api(httpx.MockTransport(lambda _: httpx.Response(429)), tmp_path)

    with pytest.raises(QuotaExhausted, match="still rate limited"):
        api.get("https://example.test/v2/thing")

    assert api.budget.remaining > 0


def test_errors_never_carry_the_ticket(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["codigo"] == "boom":
            raise httpx.ConnectError("no route", request=request)
        return httpx.Response(403)

    api = _api(httpx.MockTransport(handler), tmp_path)

    for code in ("denied", "boom"):
        with pytest.raises(ApiError) as raised:
            api.get("https://example.test/orders.json", params={"codigo": code, "ticket": TICKET})
        chain = [raised.value, raised.value.__cause__, raised.value.__context__]
        assert TICKET not in "".join(repr(error) for error in chain if error)
        assert raised.value.__cause__ is None


def test_details_are_fetched_once_and_resume_after_the_quota_runs_out(tmp_path: Path) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["ticket"] == TICKET
        code = request.url.path.rsplit("/", 1)[1]
        seen.append(code)
        return httpx.Response(404 if code == "missing" else 200, json={"payload": {"codigo": code}})

    codes = ["a", "b", "missing", "c", "a"]
    first = compra_agil.fetch_details(
        _api(httpx.MockTransport(handler), tmp_path, limit=3), _store(tmp_path), TICKET, codes
    )
    assert (first.requested, first.fetched, first.not_found) == (4, 3, 1)
    assert first.stopped is not None and first.stopped.startswith("quota")

    second = compra_agil.fetch_details(
        _api(httpx.MockTransport(handler), tmp_path, api="next-day"),
        _store(tmp_path),
        TICKET,
        codes,
    )
    assert (second.fetched, second.already_stored, second.stopped) == (1, 3, None)
    assert seen == ["a", "b", "missing", "c"]
    assert _stored(_store(tmp_path)) == [("a", 200), ("b", 200), ("c", 200), ("missing", 404)]


def test_a_bulk_load_stops_when_the_window_closes_and_keeps_what_it_fetched(
    tmp_path: Path,
) -> None:
    answers = iter([True, True, False])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"payload": {}})

    report = compra_agil.fetch_details(
        _api(httpx.MockTransport(handler), tmp_path),
        _store(tmp_path),
        TICKET,
        ["a", "b", "c", "d"],
        keep_going=lambda: next(answers),
    )

    assert report.fetched == 2
    assert report.stopped is not None and report.stopped.startswith("window")
    assert _stored(_store(tmp_path)) == [("a", 200), ("b", 200)]


def test_parallel_requests_store_every_key_once_and_respect_the_budget(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"payload": {}})

    codes = [f"code-{number:02d}" for number in range(9)]
    api = _api(httpx.MockTransport(handler), tmp_path, limit=7)
    report = compra_agil.fetch_details(api, _store(tmp_path), TICKET, codes, workers=2)

    assert report.fetched == 7
    assert report.stopped is not None and report.stopped.startswith("quota")
    assert api.budget.used == 7
    assert [key for key, _ in _stored(_store(tmp_path))] == codes[:7]


def test_classic_api_sends_the_ticket_as_a_query_parameter(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/ordenesdecompra.json")
        assert dict(request.url.params) == {"codigo": "1-1-AG25", "ticket": TICKET}
        return httpx.Response(200, json={"Cantidad": 1})

    report = classic.fetch_details(
        _api(httpx.MockTransport(handler), tmp_path),
        _store(tmp_path),
        TICKET,
        "orders",
        ["1-1-AG25"],
    )

    assert report.fetched == 1


def _changes_handler(
    calls: list[tuple[str, str, int]], *, timeout_over: timedelta | None = None
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        start = datetime.fromisoformat(params["cambio_desde"])
        end = datetime.fromisoformat(params["cambio_hasta"])
        if timeout_over is not None and end - start > timeout_over:
            return httpx.Response(504)
        calls.append((params["cambio_desde"], params["cambio_hasta"], int(params["numero_pagina"])))
        body = {"payload": {"items": [], "paginacion": {"total_paginas": 2}}}
        return httpx.Response(200, json=body)

    return handler


def test_sync_pages_every_window_and_resumes_from_the_cursor(tmp_path: Path) -> None:
    cursor = tmp_path / "state" / "cursor.json"
    since = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)
    until = since + timedelta(minutes=25)
    calls: list[tuple[str, str, int]] = []
    handler = httpx.MockTransport(_changes_handler(calls))

    # Budget for one window (two pages) and the first page of the next.
    first = compra_agil.sync_changes(
        _api(handler, tmp_path, limit=3), _store(tmp_path), TICKET, cursor, since=since, until=until
    )
    assert (first.windows, first.pages) == (1, 2)
    assert first.stopped is not None
    assert compra_agil.read_cursor(cursor) == since + timedelta(minutes=10)

    resumed_from = compra_agil.read_cursor(cursor)
    assert resumed_from is not None
    second = compra_agil.sync_changes(
        _api(handler, tmp_path, api="next-day"),
        _store(tmp_path),
        TICKET,
        cursor,
        since=resumed_from,
        until=until,
    )
    assert (second.windows, second.pages, second.stopped) == (2, 4, None)
    assert compra_agil.read_cursor(cursor) == until
    # Six pages stored once each: the page read before the quota ran out was not kept.
    keys = [key for key, _ in _stored(_store(tmp_path))]
    assert len(keys) == len(set(keys)) == 6


def test_sync_shrinks_the_window_when_the_listing_times_out(tmp_path: Path) -> None:
    since = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)
    calls: list[tuple[str, str, int]] = []
    handler = httpx.MockTransport(_changes_handler(calls, timeout_over=timedelta(minutes=5)))

    report = compra_agil.sync_changes(
        _api(handler, tmp_path, limit=1000),
        _store(tmp_path),
        TICKET,
        tmp_path / "cursor.json",
        since=since,
        until=since + timedelta(minutes=10),
    )

    assert report.stopped is None
    assert report.reached == since + timedelta(minutes=10)
    starts = sorted({start for start, _, _ in calls})
    assert starts == ["2026-10-10T12:00:00Z", "2026-10-10T12:05:00Z"]
    assert (
        json.loads((tmp_path / "cursor.json").read_text())["cambio_desde"] == "2026-10-10T12:10:00Z"
    )
