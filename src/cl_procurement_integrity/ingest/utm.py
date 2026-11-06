"""Monthly UTM series -> versioned dbt seed.

Legal thresholds are written in UTM, so every amount is converted with the value of
the month the order was sent. The series lives in the repository as a CSV where each
row records the URL it came from and the day it was retrieved.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel

from cl_procurement_integrity.ingest.bulk import _retry

logger = logging.getLogger(__name__)

SOURCE = "mindicador.cl"
URL_TEMPLATE = "https://mindicador.cl/api/utm/{year}"
SEED_NAME = "utm_monthly.csv"
FIELDS = ["month", "utm_clp", "source", "source_url", "retrieved_at"]


class _Point(BaseModel):
    fecha: datetime
    valor: int


class _Payload(BaseModel):
    codigo: str
    serie: list[_Point]


@dataclass(frozen=True)
class UtmValue:
    month: date
    utm_clp: int
    source: str
    source_url: str
    retrieved_at: date


@_retry
def fetch_year(client: httpx.Client, year: int, *, today: date) -> list[UtmValue]:
    url = URL_TEMPLATE.format(year=year)
    response = client.get(url)
    response.raise_for_status()
    payload = _Payload.model_validate(response.json())
    if payload.codigo != "utm":
        raise ValueError(f"{url}: expected the UTM series, got {payload.codigo!r}")
    return [
        # The series is dated at midnight in Chile, published in UTC.
        UtmValue(date(p.fecha.year, p.fecha.month, 1), p.valor, SOURCE, url, today)
        for p in payload.serie
    ]


def read_seed(path: Path) -> list[UtmValue]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            UtmValue(
                date.fromisoformat(row["month"]),
                int(row["utm_clp"]),
                row["source"],
                row["source_url"],
                date.fromisoformat(row["retrieved_at"]),
            )
            for row in csv.DictReader(handle)
        ]


def merge(existing: list[UtmValue], fetched: list[UtmValue]) -> list[UtmValue]:
    """Add fetched months to the series; a month whose value did not change keeps its row."""
    merged = {value.month: value for value in existing}
    for value in fetched:
        known = merged.get(value.month)
        if known is None:
            merged[value.month] = value
        elif known.utm_clp != value.utm_clp:
            logger.warning(
                "UTM for %s changed from %s to %s", value.month, known.utm_clp, value.utm_clp
            )
            merged[value.month] = value
    return [merged[month] for month in sorted(merged)]


def write_seed(values: list[UtmValue], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FIELDS)
        for value in values:
            writer.writerow(
                [
                    value.month.isoformat(),
                    value.utm_clp,
                    value.source,
                    value.source_url,
                    value.retrieved_at.isoformat(),
                ]
            )


def update_seed(client: httpx.Client, path: Path, start_year: int, end_year: int) -> int:
    """Fetch the given years and merge them into the seed. Returns the months in the seed."""
    today = date.today()
    fetched: list[UtmValue] = []
    for year in range(start_year, end_year + 1):
        fetched.extend(fetch_year(client, year, today=today))
    values = merge(read_seed(path), fetched)
    write_seed(values, path)
    return len(values)
