"""Quotations that make up the baseline the collusion screens compare against.

The quotations fetched for flagged cases are a biased sample: by construction the
same supplier wins in all of them. A baseline is every quotation of a buyer unit that
ended in an order, flagged or not. Quotations that ended in no order are not in the
bulk files and stay out of it.
"""

from __future__ import annotations

from collections.abc import Sequence

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import FACT_NAME
from cl_procurement_integrity.sql import literal

# The Compra Ágil API has no quotations from before 2025 (every `COT24` code is a 404).
FIRST_YEAR_IN_API = 25


def unit_quotation_codes(settings: Settings, buyer_units: Sequence[str]) -> list[str]:
    """Distinct quotation codes named by the orders of `buyer_units`, newest first."""
    rows = duckdb.execute(
        f"""
        select quotation_code
        from read_parquet({literal(settings.gold_dir / FACT_NAME)})
        where list_contains(?, buyer_unit_code)
          and try_cast(regexp_extract(quotation_code, 'COT(\\d\\d)$', 1) as integer) >= ?
        group by quotation_code
        order by max(sent_date) desc, quotation_code
        """,
        [list(buyer_units), FIRST_YEAR_IN_API],
    ).fetchall()
    return [str(row[0]) for row in rows]
