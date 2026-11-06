"""The wider rule: same unit and supplier, any product."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import fragmentation
from cl_procurement_integrity.detection.rules import load_rules
from cl_procurement_integrity.reports import cases

# (order_id, supplier, product, sent_date, amount in UTM)
ORDERS = [
    # Sheets and soap from one supplier on one day: 146 UTM, no product over the cap.
    (1, "S1", "SABANAS", date(2026, 5, 14), 68.0),
    (2, "S1", "JABON", date(2026, 5, 14), 78.0),
    # The same product from another supplier, 46 days apart: neither rule joins them.
    (3, "S2", "TRANSPORTE", date(2025, 3, 20), 57.0),
    (4, "S2", "TRANSPORTE", date(2025, 5, 5), 95.0),
]


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    data_dir = tmp_path_factory.mktemp("data")
    (data_dir / "gold").mkdir()
    con = duckdb.connect()
    con.execute(
        "create table source (order_id bigint, supplier varchar, product varchar, sent date, "
        "utm double)"
    )
    con.executemany("insert into source values (?, ?, ?, ?, ?)", ORDERS)
    con.execute(
        f"""
        copy (
            select order_id, order_id || '-AG26' as order_code, 'https://example.test' as order_url,
                   'Orden' as order_name, null::varchar as quotation_code, 'Aceptada' as status,
                   'AG' as order_type, sent as sent_date, null::date as cancelled_date,
                   'U1' as buyer_unit_code, 'ORG' as buyer_org_code, supplier as supplier_code,
                   product as main_product_code, product as main_product_name,
                   utm * 1000 as total_amount_clp, 1000 as utm_clp, utm as total_amount_utm,
                   1 as line_count, strftime(sent, '%Y-%m') as source_period
            from source
        ) to '{data_dir / "gold" / "fct_purchase_orders.parquet"}' (format parquet)
        """
    )
    con.close()
    return Settings(_env_file=None, data_dir=data_dir)


def _cases(settings: Settings, prefix: str) -> list[tuple[object, ...]]:
    path = settings.detection_dir / f"{prefix}_cases.parquet"
    return duckdb.sql(
        f"select rule_id, supplier_code, order_count, total_amount_utm from '{path}'"
    ).fetchall()


def test_the_wider_rule_joins_different_products_of_one_supplier(settings: Settings) -> None:
    summaries = fragmentation.detect_all(settings)

    assert [summary.rule for summary in summaries] == [
        "fragmentacion_compra_agil@v1",
        "fragmentacion_compra_agil@v2",
        "fragmentacion_compra_agil_proveedor@v1",
        "fragmentacion_compra_agil_proveedor@v2",
    ]
    assert _cases(settings, fragmentation.PREFIX) == []
    assert _cases(settings, fragmentation.SUPPLIER_PREFIX) == [
        ("fragmentacion_compra_agil_proveedor", "S1", 2, 146.0)
    ]


def test_the_main_rule_folder_does_not_load_the_wider_rule() -> None:
    assert {rule.id for rule in load_rules(Path("rules"))} == {"fragmentacion_compra_agil"}


def test_labelled_orders_are_counted_per_rule(settings: Settings, tmp_path: Path) -> None:
    fragmentation.detect_all(settings)
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "informe,organismo,tipo_codigo,codigo,fuente\n"
        "0431,Hospital,orden,1-AG26,x\n"
        "0431,Hospital,orden,2-AG26,x\n"
        "0067,CONAF,orden,3-AG26,x\n",
        encoding="utf-8",
    )

    coverage = cases._labelled_coverage(settings, labels)

    assert [
        (row["informe"], row["orders"], row["main_rule"], row["supplier_rule"]) for row in coverage
    ] == [("0067", 1, 0, 0), ("0431", 2, 0, 2)]
