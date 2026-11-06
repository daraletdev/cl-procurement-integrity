from datetime import date
from pathlib import Path

import httpx
import pytest

from cl_procurement_integrity.ingest import utm
from cl_procurement_integrity.ingest.utm import UtmValue

TODAY = date(2026, 10, 11)


def _client(series: dict[int, list[dict[str, object]]], codigo: str = "utm") -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        year = int(request.url.path.rsplit("/", 1)[1])
        return httpx.Response(200, json={"codigo": codigo, "serie": series[year]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def _value(month: date, utm_clp: int, retrieved_at: date = TODAY) -> UtmValue:
    url = utm.URL_TEMPLATE.format(year=month.year)
    return UtmValue(month, utm_clp, utm.SOURCE, url, retrieved_at)


def test_fetch_year_maps_each_point_to_its_month() -> None:
    client = _client({2025: [{"fecha": "2025-02-01T03:00:00.000Z", "valor": 67294}]})

    assert utm.fetch_year(client, 2025, today=TODAY) == [_value(date(2025, 2, 1), 67294)]


def test_fetch_year_rejects_another_indicator() -> None:
    client = _client({2025: []}, codigo="uf")

    with pytest.raises(ValueError):
        utm.fetch_year(client, 2025, today=TODAY)


def test_merge_keeps_unchanged_rows_and_replaces_changed_ones() -> None:
    earlier = date(2026, 1, 1)
    existing = [_value(date(2025, 1, 1), 67429, earlier), _value(date(2025, 2, 1), 1, earlier)]
    fetched = [
        _value(date(2025, 3, 1), 68034),
        _value(date(2025, 2, 1), 67294),
        _value(date(2025, 1, 1), 67429),
    ]

    assert utm.merge(existing, fetched) == [
        _value(date(2025, 1, 1), 67429, earlier),
        _value(date(2025, 2, 1), 67294),
        _value(date(2025, 3, 1), 68034),
    ]


def test_seed_round_trip(tmp_path: Path) -> None:
    values = [_value(date(2025, 1, 1), 67429), _value(date(2025, 2, 1), 67294)]
    path = tmp_path / "seeds" / utm.SEED_NAME

    utm.write_seed(values, path)

    assert path.read_text(encoding="utf-8").splitlines()[0] == ",".join(utm.FIELDS)
    assert utm.read_seed(path) == values
