import io
import zipfile
from pathlib import Path

import duckdb
import httpx
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.ingest import bulk
from cl_procurement_integrity.ingest.bulk import Period
from cl_procurement_integrity.schemas.oc_bulk import REQUIRED_COLUMNS, missing_required

CSV = (
    '"Codigo";"IDItem";"Nombre";"totalLineaNeto"\r\n'
    '"1-1-AG25";1;"Adquisición \u201cferretería\u201d";"100,5"\r\n'
    '"1-1-AG25";2;"línea con\r\nsalto; y punto y coma";"200"\r\n'
).encode("cp1252")


def _zip(csv: bytes = CSV) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("2025-4.csv", csv)
    return buffer.getvalue()


def _client(state: dict[str, str | int]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if state["status"] != 200:
            return httpx.Response(int(state["status"]))
        headers = {"etag": str(state["etag"]), "last-modified": "Thu, 17 Sep 2026 14:40:07 GMT"}
        if request.method == "HEAD":
            return httpx.Response(200, headers=headers)
        state["downloads"] = int(state["downloads"]) + 1
        return httpx.Response(200, headers=headers, content=_zip())

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_period_range_crosses_years() -> None:
    periods = bulk.period_range(Period.parse("2024-11"), Period.parse("2025-02"))

    assert [str(p) for p in periods] == ["2024-11", "2024-12", "2025-01", "2025-02"]


def test_period_rejects_invalid_month() -> None:
    with pytest.raises(ValueError):
        Period.parse("2025-13")


def test_transcode_handles_cp1252_and_undefined_bytes() -> None:
    out = io.BytesIO()

    bulk.transcode_to_utf8(io.BytesIO(b"\x93\xf3\x94 \x81"), out)

    assert out.getvalue().decode("utf-8") == "“ó” \x81"


def test_missing_required_reports_absent_columns() -> None:
    assert missing_required(REQUIRED_COLUMNS) == []
    assert missing_required(REQUIRED_COLUMNS - {"totalLineaNeto"}) == ["totalLineaNeto"]


def test_ingest_month_writes_raw_parquet_and_metadata(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path)
    state: dict[str, str | int] = {"status": 200, "etag": "v1", "downloads": 0}

    result = bulk.ingest_month(settings, _client(state), Period(2025, 4))

    partition = tmp_path / "bronze/oc_bulk/year=2025/month=04"
    assert result.status == "ingested"
    assert result.extraction is not None
    assert result.extraction.rows == 2
    assert result.extraction.etag == "v1"
    assert "totalLineaNeto" not in result.extraction.missing_required
    assert "TotalNetoOC" in result.extraction.missing_required
    assert bulk.read_extraction(partition) == result.extraction
    rows = duckdb.sql(
        f"SELECT IDItem, Nombre, totalLineaNeto FROM '{partition / bulk.PARQUET_NAME}' ORDER BY 1"
    ).fetchall()
    assert rows == [
        ("1", "Adquisición “ferretería”", "100,5"),
        ("2", "línea con\r\nsalto; y punto y coma", "200"),
    ]
    assert [p.name for p in partition.parent.iterdir()] == ["month=04"]


def test_ingest_month_skips_unchanged_and_refetches_republished(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path)
    state: dict[str, str | int] = {"status": 200, "etag": "v1", "downloads": 0}
    client = _client(state)

    bulk.ingest_month(settings, client, Period(2025, 4))
    assert bulk.ingest_month(settings, client, Period(2025, 4)).status == "unchanged"
    assert state["downloads"] == 1

    state["etag"] = "v2"
    republished = bulk.ingest_month(settings, client, Period(2025, 4))
    assert republished.status == "ingested"
    assert republished.extraction is not None and republished.extraction.etag == "v2"
    assert state["downloads"] == 2


def test_ingest_month_reports_unpublished_month(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path)
    state: dict[str, str | int] = {"status": 404, "etag": "", "downloads": 0}

    result = bulk.ingest_month(settings, _client(state), Period(2026, 12))

    assert result.status == "not_published"
    assert not (tmp_path / "bronze").exists()
