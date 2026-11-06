"""Monthly purchase-order bulk files -> raw Parquet in bronze.

One partition per month: `data.parquet` (every column as text, exactly as published)
plus `_extraction.json` describing where the data came from. A month is fetched again
only when the publisher replaces the file (its ETag changes).
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Literal

import duckdb
import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.schemas.oc_bulk import missing_required
from cl_procurement_integrity.sql import literal

logger = logging.getLogger(__name__)

SOURCE = "oc_bulk"
URL_TEMPLATE = "https://transparenciachc.blob.core.windows.net/oc-da/{year}-{month}.zip"
PARQUET_NAME = "data.parquet"
METADATA_NAME = "_extraction.json"

_CHUNK = 1 << 20

# The files are Windows-1252 with a few bytes that encoding leaves undefined. Decoding
# as Latin-1 never fails; this table then fixes the 0x80-0x9F range where the two differ.
_CP1252_FIXES = {
    byte: bytes([byte]).decode("cp1252")
    for byte in range(0x80, 0xA0)
    if byte not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)
}


@dataclass(frozen=True, order=True)
class Period:
    year: int
    month: int

    @classmethod
    def parse(cls, text: str) -> Period:
        year, month = text.split("-")
        period = cls(int(year), int(month))
        if not 1 <= period.month <= 12:
            raise ValueError(f"invalid month in {text!r}")
        return period

    def next(self) -> Period:
        return Period(self.year + 1, 1) if self.month == 12 else Period(self.year, self.month + 1)

    def __str__(self) -> str:
        return f"{self.year}-{self.month:02d}"


def period_range(start: Period, end: Period) -> list[Period]:
    """Every month from `start` to `end`, both included."""
    periods = []
    current = start
    while current <= end:
        periods.append(current)
        current = current.next()
    return periods


@dataclass(frozen=True)
class Extraction:
    source: str
    period: str
    url: str
    etag: str | None
    last_modified: str | None
    zip_bytes: int
    zip_sha256: str
    csv_member: str
    rows: int
    columns: list[str]
    missing_required: list[str]
    extracted_at: str


@dataclass(frozen=True)
class Result:
    period: Period
    status: Literal["ingested", "unchanged", "not_published"]
    extraction: Extraction | None = None


def transcode_to_utf8(src: IO[bytes], dst: IO[bytes]) -> None:
    while chunk := src.read(_CHUNK):
        dst.write(chunk.decode("latin-1").translate(_CP1252_FIXES).encode("utf-8"))


def csv_to_parquet(csv_path: Path, parquet_path: Path) -> tuple[int, list[str]]:
    """Write a UTF-8, semicolon-separated CSV as Parquet without typing any column."""
    con = duckdb.connect()
    try:
        # COPY does not accept bound parameters for its paths.
        con.execute(
            f"""
            COPY (
                SELECT * FROM read_csv(
                    {literal(csv_path)},
                    delim=';', quote='"', escape='"', header=true, all_varchar=true
                )
            ) TO {literal(parquet_path)} (FORMAT parquet, COMPRESSION zstd)
            """
        )
        described = con.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)", [str(parquet_path)]
        ).fetchall()
        counted = con.execute(
            "SELECT count(*) FROM read_parquet(?)", [str(parquet_path)]
        ).fetchone()
    finally:
        con.close()
    assert counted is not None
    return int(counted[0]), [str(row[0]) for row in described]


def _is_transient(error: BaseException) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500 or error.response.status_code == 429
    return isinstance(error, httpx.TransportError)


_retry = retry(
    retry=retry_if_exception(_is_transient),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, max=60),
    reraise=True,
)


@_retry
def _remote_etag(client: httpx.Client, url: str) -> tuple[bool, str | None]:
    """Whether the file is published, and its current ETag."""
    response = client.head(url)
    if response.status_code == 404:
        return False, None
    response.raise_for_status()
    return True, response.headers.get("etag")


@_retry
def _download(client: httpx.Client, url: str, dest: Path) -> tuple[str | None, str | None, str]:
    """Stream `url` to `dest`. Returns (etag, last_modified, sha256)."""
    digest = hashlib.sha256()
    with client.stream("GET", url) as response:
        response.raise_for_status()
        with dest.open("wb") as out:
            for chunk in response.iter_bytes(_CHUNK):
                digest.update(chunk)
                out.write(chunk)
        return (
            response.headers.get("etag"),
            response.headers.get("last-modified"),
            digest.hexdigest(),
        )


def read_extraction(partition: Path) -> Extraction | None:
    path = partition / METADATA_NAME
    if not path.exists():
        return None
    return Extraction(**json.loads(path.read_text(encoding="utf-8")))


def ingest_month(
    settings: Settings, client: httpx.Client, period: Period, *, force: bool = False
) -> Result:
    url = URL_TEMPLATE.format(year=period.year, month=period.month)
    partition = settings.bronze_partition(SOURCE, period.year, period.month)

    published, etag = _remote_etag(client, url)
    if not published:
        return Result(period, "not_published")
    existing = read_extraction(partition)
    if existing and not force and etag is not None and existing.etag == etag:
        return Result(period, "unchanged", existing)

    partition.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=partition.parent, prefix=".tmp-") as tmp:
        work = Path(tmp)
        zip_path = work / "download.zip"
        etag, last_modified, sha256 = _download(client, url, zip_path)

        with zipfile.ZipFile(zip_path) as archive:
            members = [name for name in archive.namelist() if name.lower().endswith(".csv")]
            if len(members) != 1:
                raise ValueError(f"{url}: expected one CSV in the archive, found {members}")
            csv_path = work / "data.csv"
            with archive.open(members[0]) as src, csv_path.open("wb") as dst:
                transcode_to_utf8(src, dst)

        staged = work / "partition"
        staged.mkdir()
        rows, columns = csv_to_parquet(csv_path, staged / PARQUET_NAME)
        extraction = Extraction(
            source=SOURCE,
            period=str(period),
            url=url,
            etag=etag,
            last_modified=last_modified,
            zip_bytes=zip_path.stat().st_size,
            zip_sha256=sha256,
            csv_member=members[0],
            rows=rows,
            columns=columns,
            missing_required=missing_required(columns),
            extracted_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        (staged / METADATA_NAME).write_text(
            json.dumps(asdict(extraction), ensure_ascii=False, indent=2), encoding="utf-8"
        )

        if partition.exists():
            shutil.rmtree(partition)
        staged.rename(partition)

    if extraction.missing_required:
        logger.warning("%s: missing required columns %s", period, extraction.missing_required)
    return Result(period, "ingested", extraction)
