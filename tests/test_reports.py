"""The case report over a synthetic gold layer with quotation details."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import fragmentation
from cl_procurement_integrity.detection.rules import load_rules
from cl_procurement_integrity.dossiers.build import DISCLAIMER
from cl_procurement_integrity.reports import cases

RULES = load_rules(Path("rules"))

# (order, unit, supplier, bidders on its quotation, budget in UTM, what it asked for)
ORDERS = [
    # The same request twice on one day, one bidder, budgets at the cap.
    (1, "U1", "S1", 1, 99.0, "A"),
    (2, "U1", "S1", 1, 99.0, "A"),
    # The same request twice, with three bidders on one quotation.
    (3, "U2", "S2", 1, 99.0, "B"),
    (4, "U2", "S2", 3, 99.0, "B"),
    # The same request twice, but one budget well under the cap.
    (5, "U3", "S3", 1, 99.0, "C"),
    (6, "U3", "S3", 1, 60.0, "C"),
    # The second quotation was never fetched.
    (7, "U4", "S4", 1, 99.0, "D"),
    (8, "U4", "S4", None, None, None),
    # One bidder and budgets at the cap, but two different requests.
    (9, "U5", "S5", 1, 99.0, "E"),
    (10, "U5", "S5", 1, 99.0, "F"),
]


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    data_dir = tmp_path_factory.mktemp("data")
    gold = data_dir / "gold"
    gold.mkdir()
    con = duckdb.connect()
    con.execute(
        """
        create table source (order_id bigint, unit varchar, supplier varchar, bidders bigint,
                             budget double, request varchar)
        """
    )
    con.executemany("insert into source values (?, ?, ?, ?, ?, ?)", ORDERS)
    con.execute(
        f"""
        copy (
            select
                order_id, order_id || '-AG25' as order_code,
                'https://example.test/' || order_id as order_url, 'Orden' as order_name,
                order_id || '-COT25' as quotation_code, 'Aceptada' as status, 'AG' as order_type,
                date '{date(2025, 3, 3)}' as sent_date, null::date as cancelled_date,
                unit as buyer_unit_code, 'ORG' as buyer_org_code, supplier as supplier_code,
                'P1' as main_product_code, 'Producto' as main_product_name,
                95000.0 as total_amount_clp, 1000 as utm_clp, 95.0 as total_amount_utm,
                1 as line_count, '2025-03' as source_period, null::varchar as tender_code
            from source
            union all
            -- U1 bought the same product through a framework agreement two months before.
            select
                99, '99-CM25', 'https://example.test/99', 'Convenio', null, 'Aceptada', 'CM',
                date '2025-01-03', null, 'U1', 'ORG', 'S9', 'P1', 'Producto', 95000.0, 1000,
                95.0, 1, '2025-01', null
        ) to '{gold / "fct_purchase_orders.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (
            select
                order_id || '-COT25' as quotation_code, order_id,
                timestamp '2025-02-27 10:00' as published_at,
                timestamp '2025-02-28 10:00' as closed_at, 24.0 as hours_open,
                budget * 1000 as budget_clp, budget as budget_utm, bidders as bidder_count,
                'Proveedor ' || supplier as selected_supplier_name, true as selected_is_lowest,
                request as request_key, '190 EA Producto ' || request as request_summary,
                1 as requested_lines, false as unit_quantities_only,
                'Compra' as quotation_name,
                case when unit = 'U2' then 'Si supera las 100 UTM, cotizar a $1. Gracias' end
                    as quotation_description,
                unit = 'U2' as mentions_cap,
                timestamptz '2026-10-12 23:00:00-03' as fetched_at
            from source
            where bidders is not null
        ) to '{gold / "fct_quotations.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (select distinct unit as buyer_unit_code, 'Unidad ' || unit as buyer_unit_name,
                     '1-9' as buyer_unit_rut, 'Organismo ' || unit as buyer_org_name,
                     'Salud' as buyer_sector, 'Región' as buyer_region from source)
        to '{gold / "dim_buyer_units.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (select distinct supplier as supplier_code, 'Proveedor ' || supplier as supplier_name,
                     '2-7' as supplier_rut from source)
        to '{gold / "dim_suppliers.parquet"}' (format parquet)
        """
    )
    # Every order buys the same single line, except those of U2, which differ in quantity.
    (data_dir / "silver").mkdir()
    con.execute(
        f"""
        copy (select order_id, 'P1' as product_code,
                     case when unit = 'U2' then order_id else 10 end::double as quantity,
                     80000.0 as line_net_amount
              from source
              union all
              select 99, 'P1', 10.0, 80000.0)
        to '{data_dir / "silver" / "order_lines.parquet"}' (format parquet)
        """
    )
    # Every order of U3 was bought for a named patient.
    con.execute(
        f"""
        copy (select order_id,
                     case when unit = 'U3' then 'Para paciente ficha 123' else 'Pedido' end
                         as order_description
              from source)
        to '{data_dir / "silver" / "orders.parquet"}' (format parquet)
        """
    )
    con.close()
    result = Settings(_env_file=None, data_dir=data_dir)
    fragmentation.detect(result, RULES)
    return result


def _by_unit(settings: Settings) -> dict[str, cases.Row]:
    scored = cases.scored_cases(settings, min_score=0.0, rule_version=2)
    return {case["buyer_unit_name"].removeprefix("Unidad "): case for case in scored}


def test_a_case_is_split_with_identical_requests_on_one_day_at_the_cap(
    settings: Settings,
) -> None:
    by_unit = _by_unit(settings)

    assert {unit: cases.is_split(case) for unit, case in by_unit.items()} == {
        "U1": True,
        "U2": True,
        "U3": False,
        "U4": False,
        "U5": False,
    }
    assert (by_unit["U2"]["identical_requests"], by_unit["U2"]["split_max_bidders"]) == (2, 3)
    assert by_unit["U2"]["split_budget_utm"] == 198.0


def test_a_case_is_strong_only_with_every_quotation_one_bidder_and_budgets_at_the_cap(
    settings: Settings,
) -> None:
    strong = {unit: cases.is_strong(case) for unit, case in _by_unit(settings).items()}

    assert strong == {"U1": True, "U2": False, "U3": False, "U4": False, "U5": True}


def test_report_counts_each_step_and_details_the_split_cases(settings: Settings) -> None:
    report = cases.render(settings, RULES, min_score=0.0)

    assert DISCLAIMER in report
    assert "| Score de 0,0 o más | 5 |" in report
    assert "| Con al menos una cotización consultada | 5 |" in report
    assert "cada una en el tope** | **2** |" in report
    assert "| De ellos, con más de un oferente en alguna de esas cotizaciones | 1 |" in report
    assert "| Con la cotización de todas sus órdenes consultada | 4 |" in report
    assert "| Ambas cosas (un solo oferente y presupuesto en el tope) | 2 |" in report
    assert "| De ellos, además con solicitudes idénticas el mismo día | 1 |" in report
    assert " Organismo U1 → Proveedor S1" in report
    assert " Organismo U2 → Proveedor S2" in report
    assert "### 4.2" in report
    assert "### 4.3" not in report
    assert (
        "2 cotizaciones pidieron exactamente lo mismo (mismos productos, cantidades y "
        "unidades) y se publicaron el 27-02-2025, entre las 10:00 y las 10:00. Presupuesto "
        "de cada una: 99,00 UTM en todas. Cada una pidió: 190 EA Producto A."
    ) in report
    assert "[1-AG25](https://example.test/1)" in report
    assert "| 1-COT25 | 27-02-2025 10:00 | A | 99,00 | 1 |" in report
    # The case with three bidders stays in the main list: competition does not undo it.
    assert "En 1 de las 2 cotizaciones cotizó más de un proveedor (hasta 3)" in report
    assert "nombra el tope de 100 UTM: «Si supera las 100 UTM, cotizar a $1»" in report


def test_strong_cases_without_identical_requests_are_listed_apart(settings: Settings) -> None:
    report = cases.render(settings, RULES, min_score=0.0)
    listed_apart = report.split("## 7. Casos de un solo oferente")[1].split("## 8.")[0]

    assert "Proveedor S5" in listed_apart
    assert "Proveedor S1" not in listed_apart


def test_single_bidder_is_read_against_the_other_quotations_of_the_organisation(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cases, "MIN_REFERENCE_QUOTATIONS", 5)
    strong = _by_unit(settings)["U1"]

    # The seven other fetched quotations of the organisation: six had one bidder.
    assert strong["reference_quotations"] == 7
    assert strong["reference_single_rate"] == pytest.approx(6 / 7)
    report = cases.render(settings, RULES, min_score=0.0)
    assert "de las 9 cotizaciones consultadas, 8 (89 %)" in report
    assert "En las otras 7 cotizaciones consultadas del mismo organismo, el 86 % tuvo" in report
    assert "| 50 % o más | 2 |" in report


def test_cases_without_enough_other_quotations_have_no_reference(settings: Settings) -> None:
    report = cases.render(settings, RULES, min_score=0.0)

    assert "| Sin cotizaciones suficientes para comparar | 2 |" in report
    assert "| sin referencia |" in report


def test_score_is_checked_against_the_identical_request_pattern() -> None:
    # Every case with the pattern above every case without it, then no difference.
    assert cases._separation([0.9, 0.8, 0.2], [True, True, False]) == 1.0
    assert cases._separation([0.5, 0.5], [True, False]) == 0.5
    assert cases._separation([0.5], [True]) is None


def test_report_compares_each_signal_with_the_pattern(settings: Settings) -> None:
    report = cases.render(settings, RULES, min_score=0.0)

    assert "## 8. Qué dice esto del score" in report
    assert "| `montos_identicos` | 0,15 |" in report
    assert "| `score` |  |" in report


def test_identical_orders_on_one_day_need_no_quotations(settings: Settings) -> None:
    found, per_year = cases.identical_orders(settings, rule_version=2)
    by_org = {case["buyer_org_name"]: case for case in found}

    assert per_year == {2025: 5}
    assert sorted(by_org) == ["Organismo U1", "Organismo U3", "Organismo U4", "Organismo U5"]
    assert (by_org["Organismo U1"]["identical_orders"], by_org["Organismo U1"]["utm_involved"]) == (
        2,
        190.0,
    )


def test_report_asks_the_same_of_the_earlier_rule_version(settings: Settings) -> None:
    report = cases.render(settings, RULES, min_score=0.0)

    assert "## 9. Antes del cambio de norma: el tope de 30 UTM" in report
    assert "La regla de ese período marca 0 casos." in report
    # Where both exist: U1 has identical orders and requests; U3, U4 and U5 only the orders.
    assert "de los 4 casos con órdenes idénticas y cotizaciones consultadas, 1 (25 %)" in report
    assert "## 10. Límites" in report


def test_order_texts_and_other_procedures_give_each_case_a_reading(settings: Settings) -> None:
    by_unit = _by_unit(settings)

    assert (by_unit["U1"]["other_before"], by_unit["U1"]["other_after"]) == (1, 0)
    assert by_unit["U3"]["patient_share"] == 1.0
    assert {unit: cases.reading(case) for unit, case in by_unit.items()} == {
        "U1": cases.AGGRAVATED,
        "U2": cases.AGGRAVATED,  # its quotation text names the cap
        "U3": cases.EXPLAINED,
        "U4": cases.UNEXPLAINED,
        "U5": cases.UNEXPLAINED,
    }
    report = cases.render(settings, RULES, min_score=0.0)
    assert "| Con agravantes | 2 |" in report
    assert "- **Lectura**: con agravantes (mismo producto por licitación o convenio)." in report


def test_report_is_written_to_the_given_path(settings: Settings, tmp_path: Path) -> None:
    path = cases.write(settings, RULES, tmp_path / "informes" / "casos.md", min_score=0.0)

    assert path.read_text(encoding="utf-8").startswith("# Casos de fragmentación")


def test_priority_needs_identical_orders_at_the_cap_on_one_day(settings: Settings) -> None:
    rows = dict(
        duckdb.sql(
            f"""
            select case_id, is_priority
            from '{settings.detection_dir / fragmentation.CASES_NAME}'
            where rule_version = 2
            """
        ).fetchall()
    )
    found, _ = cases.identical_orders(settings, rule_version=2)

    assert {case_id for case_id, priority in rows.items() if priority} == {
        case["case_id"] for case in found
    }
    assert 0 < len(found) < len(rows)
