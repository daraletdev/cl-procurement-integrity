from pathlib import Path

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.baseline import unit_quotation_codes

ORDERS = [
    ("U1", "10-1-COT25", "2025-03-01"),
    ("U1", "10-1-COT25", "2025-03-02"),  # two orders from one quotation
    ("U1", "10-2-COT26", "2026-01-05"),
    ("U1", "10-9-COT24", "2025-01-03"),  # the API has no 2024 quotations
    ("U1", None, "2025-04-01"),
    ("U2", "20-1-COT25", "2025-05-01"),
    ("U3", "30-1-COT25", "2025-06-01"),
]


def test_baseline_lists_each_quotation_of_the_units_once(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    settings.gold_dir.mkdir(parents=True)
    con = duckdb.connect()
    con.execute(
        "create table fact (buyer_unit_code varchar, quotation_code varchar, sent_date date)"
    )
    con.executemany("insert into fact values (?, ?, ?)", ORDERS)
    con.execute(f"copy fact to '{settings.gold_dir / 'fct_purchase_orders.parquet'}'")

    codes = unit_quotation_codes(settings, ["U1", "U2"])

    assert codes == ["10-2-COT26", "20-1-COT25", "10-1-COT25"]
