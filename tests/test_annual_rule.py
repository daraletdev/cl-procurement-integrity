"""The annual rule (Directive 35/2025): one unit, supplier and rubro over a year."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import annual
from cl_procurement_integrity.detection.rules import load_annual_rules
from cl_procurement_integrity.dossiers.build import DISCLAIMER
from cl_procurement_integrity.reports import annual as annual_report

RULES = load_annual_rules(Path("rules") / annual.RULES_DIR)

# (order_id, supplier, sent_date, amount in UTM, cancelled)
ORDERS = [
    # Gauze from S1 in three months: two orders at the cap and one smaller one.
    (1, "S1", date(2026, 1, 10), 95.0, False),
    (2, "S1", date(2026, 3, 12), 96.0, False),
    (3, "S1", date(2026, 5, 14), 50.0, False),
    # Before the directive, and cancelled: neither counts.
    (4, "S1", date(2025, 12, 1), 90.0, False),
    (5, "S1", date(2026, 6, 1), 90.0, True),
    # Gloves from S2 in two months only: over the cap, but not spread enough.
    (6, "S2", date(2026, 2, 1), 70.0, False),
    (7, "S2", date(2026, 2, 20), 70.0, False),
    (8, "S2", date(2026, 4, 1), 70.0, False),
    # Gauze from S3 once: with S1 it pushes the unit's gauze further over the cap.
    (9, "S3", date(2026, 7, 1), 20.0, False),
]
# (order_id, category, net amount): order 3 is 60 % gauze and 40 % gloves.
LINES = [
    (1, "GASA", 1.0),
    (2, "GASA", 1.0),
    (3, "GASA", 60.0),
    (3, "GUANTE", 40.0),
    (4, "GASA", 1.0),
    (5, "GASA", 1.0),
    (6, "GUANTE", 1.0),
    (7, "GUANTE", 1.0),
    (8, "GUANTE", 1.0),
    (9, "GASA", 1.0),
]


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    result = Settings(_env_file=None, data_dir=tmp_path_factory.mktemp("data"))
    for directory in (result.gold_dir, result.silver_dir):
        directory.mkdir(parents=True)
    con = duckdb.connect()
    con.execute(
        "create table source (order_id bigint, supplier varchar, sent date, utm double, "
        "cancelled boolean)"
    )
    con.executemany("insert into source values (?, ?, ?, ?, ?)", ORDERS)
    con.execute(
        f"""
        copy (
            select order_id, order_id || '-AG26' as order_code, 'https://example.test' as order_url,
                   'Orden' as order_name, null::varchar as quotation_code, 'Aceptada' as status,
                   'AG' as order_type, sent as sent_date,
                   case when cancelled then sent end as cancelled_date,
                   'U1' as buyer_unit_code, 'ORG' as buyer_org_code, supplier as supplier_code,
                   utm * 1000 as total_amount_clp, 1000 as utm_clp, utm as total_amount_utm,
                   strftime(sent, '%Y-%m') as source_period
            from source
        ) to '{result.gold_dir / "fct_purchase_orders.parquet"}' (format parquet)
        """
    )
    con.execute("create table lines (order_id bigint, category varchar, net double)")
    con.executemany("insert into lines values (?, ?, ?)", LINES)
    con.execute(
        f"""
        copy (
            select order_id, category as category_code, 'Rubro ' || category as category_name,
                   'Salud' as rubro_n1, 'Insumos' as rubro_n2, category as rubro_n3,
                   net as line_net_amount
            from lines
        ) to '{result.silver_dir / "order_lines.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (select 'U1' as buyer_unit_code, 'Bodega' as buyer_unit_name,
                     'Hospital Uno' as buyer_org_name, 'Salud' as buyer_sector)
        to '{result.gold_dir / "dim_buyer_units.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (select * from (values ('S1', 'Proveedor Uno'), ('S2', 'Proveedor Dos'))
                     as suppliers(supplier_code, supplier_name))
        to '{result.gold_dir / "dim_suppliers.parquet"}' (format parquet)
        """
    )
    con.close()
    annual.detect_all(result)
    return result


def test_published_rule_starts_with_the_directive() -> None:
    (rule,) = RULES

    assert rule.key == "fragmentacion_compra_agil_anual@v1"
    assert (rule.vigente_desde, rule.umbral_utm) == (date(2025, 12, 22), 100)


def test_a_case_needs_one_supplier_over_the_cap_in_enough_months(settings: Settings) -> None:
    cases = duckdb.sql(
        f"""
        select supplier_code, rubro_code, year, order_count, month_count, amount_utm,
               at_cap_share, is_priority
        from '{settings.detection_dir / annual.CASES_NAME}'
        """
    ).fetchall()

    # Order 3 adds only its gauze lines: 60 % of 50 UTM.
    assert cases == [
        ("S1", "GASA", 2026, 3, 3, pytest.approx(95 + 96 + 30), pytest.approx(2 / 3), True)
    ]


def test_case_orders_keep_the_part_of_each_order_in_the_rubro(settings: Settings) -> None:
    orders = duckdb.sql(
        f"""
        select order_id, rubro_amount_utm, at_cap
        from '{settings.detection_dir / annual.CASE_ORDERS_NAME}' order by order_id
        """
    ).fetchall()

    assert orders == [(1, 95.0, True), (2, 96.0, True), (3, pytest.approx(30.0), False)]


def test_directive_criterion_counts_any_supplier(settings: Settings) -> None:
    con = annual_report._connect(settings)

    row = annual_report.directive_criterion(con, RULES[0])

    # Gauze (S1 and S3) and gloves (S2 and order 3) both pass 100 UTM.
    assert (row["groups"], row["over"]) == (2, 2)
    assert row["amount_utm"] == pytest.approx(95 + 96 + 50 + 210 + 20)


def test_report_lists_the_priority_cases(settings: Settings, tmp_path: Path) -> None:
    report = annual_report.write(settings, RULES, tmp_path / "anual.md").read_text(encoding="utf-8")

    assert DISCLAIMER in report
    assert "Marca 1 casos por 221 UTM" in report
    assert (
        "| Hospital Uno | Bodega | Proveedor Uno | Rubro GASA | 3 | 3 | 10-01 a 14-05 | 221 |"
        in (report)
    )
