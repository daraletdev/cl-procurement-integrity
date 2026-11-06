"""Detection and dossiers over a small synthetic gold layer."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import fragmentation
from cl_procurement_integrity.detection.rules import load_rules
from cl_procurement_integrity.dossiers import build as dossiers
from cl_procurement_integrity.graph import analytics

RULES = load_rules(Path("rules"))

# (order_id, unit, supplier, sent_date, amount in UTM, cancelled_date, status)
Order = tuple[int, str, str, date, float, date | None, str]
ORDERS: list[Order] = [
    # U1/S1: three orders within the window add up to 120 UTM; the fourth comes too late.
    (1, "U1", "S1", date(2025, 3, 1), 40, None, "Aceptada"),
    (2, "U1", "S1", date(2025, 3, 3), 40, None, "Aceptada"),
    (3, "U1", "S1", date(2025, 3, 8), 40, None, "Aceptada"),
    (4, "U1", "S1", date(2025, 3, 20), 40, None, "Aceptada"),
    # U1/S2: two orders that stay under the threshold together.
    (5, "U1", "S2", date(2025, 3, 1), 40, None, "Aceptada"),
    (6, "U1", "S2", date(2025, 3, 2), 40, None, "Aceptada"),
    # U2/S1: the 30 UTM threshold applies up to 11-12-2024; the 12-12 order is under 100.
    (7, "U2", "S1", date(2024, 12, 10), 20, None, "Aceptada"),
    (8, "U2", "S1", date(2024, 12, 11), 20, None, "Aceptada"),
    (9, "U2", "S1", date(2024, 12, 12), 20, None, "Aceptada"),
    # U3/S1: an order above the threshold is not part of a run.
    (10, "U3", "S1", date(2025, 5, 5), 60, None, "Aceptada"),
    (11, "U3", "S1", date(2025, 5, 5), 150, None, "Aceptada"),
    (12, "U3", "S1", date(2025, 5, 5), 60, None, "Aceptada"),
    # U4/S1: cancelled orders and excluded statuses do not count.
    (13, "U4", "S1", date(2025, 6, 1), 60, None, "Aceptada"),
    (14, "U4", "S1", date(2025, 6, 1), 60, date(2025, 6, 2), "Aceptada"),
    (15, "U4", "S1", date(2025, 6, 1), 60, None, "Cancelacion solicitada"),
]


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    data_dir = tmp_path_factory.mktemp("data")
    gold = data_dir / "gold"
    gold.mkdir()
    con = duckdb.connect()
    con.execute(
        """
        create table fact (
            order_id bigint, order_code varchar, order_url varchar, order_name varchar,
            quotation_code varchar, status varchar, order_type varchar, sent_date date,
            cancelled_date date, buyer_unit_code varchar, buyer_org_code varchar,
            supplier_code varchar, main_product_code varchar, main_product_name varchar,
            total_amount_clp double, utm_clp integer, total_amount_utm double,
            line_count bigint, source_period varchar
        )
        """
    )
    for order_id, unit, supplier, sent, utm, cancelled, status in ORDERS:
        con.execute(
            "insert into fact values (?, ?, ?, 'Orden', null, ?, 'AG', ?, ?, ?, 'ORG', ?, "
            "'P1', 'Producto', ?, 1000, ?, 1, ?)",
            [
                order_id,
                f"{order_id}-AG25",
                f"https://example.test/{order_id}",
                status,
                sent,
                cancelled,
                unit,
                supplier,
                utm * 1000,
                utm,
                sent.strftime("%Y-%m"),
            ],
        )
    con.execute(f"copy fact to '{gold / 'fct_purchase_orders.parquet'}' (format parquet)")
    con.execute(
        f"""
        copy (select distinct buyer_unit_code, 'Unidad ' || buyer_unit_code as buyer_unit_name,
                     '1-9' as buyer_unit_rut, 'Organismo' as buyer_org_name,
                     'Región' as buyer_region from fact)
        to '{gold / "dim_buyer_units.parquet"}' (format parquet)
        """
    )
    con.execute(
        f"""
        copy (select distinct supplier_code, 'Proveedor ' || supplier_code as supplier_name,
                     '2-7' as supplier_rut from fact)
        to '{gold / "dim_suppliers.parquet"}' (format parquet)
        """
    )
    con.close()
    result = Settings(_env_file=None, data_dir=data_dir)
    fragmentation.detect(result, RULES)
    return result


def _cases(settings: Settings) -> dict[tuple[str, str], tuple[object, ...]]:
    cases = settings.detection_dir / fragmentation.CASES_NAME
    orders = settings.detection_dir / fragmentation.CASE_ORDERS_NAME
    rows = duckdb.sql(
        f"""
        select buyer_unit_code, supplier_code, rule_version, order_count,
               cases.total_amount_utm, list(order_id order by order_id), case_id
        from '{cases}' as cases join '{orders}' using (case_id)
        group by all
        """
    ).fetchall()
    return {(row[0], row[1]): row[2:] for row in rows}


def test_runs_are_split_by_the_window_and_need_to_exceed_the_threshold(settings: Settings) -> None:
    cases = _cases(settings)

    assert cases[("U1", "S1")][:4] == (2, 3, 120.0, [1, 2, 3])
    assert ("U1", "S2") not in cases


def test_each_order_is_judged_by_the_rule_in_force_when_it_was_sent(settings: Settings) -> None:
    assert _cases(settings)[("U2", "S1")][:4] == (1, 2, 40.0, [7, 8])


def test_orders_above_the_threshold_or_cancelled_are_left_out(settings: Settings) -> None:
    cases = _cases(settings)

    assert cases[("U3", "S1")][:4] == (2, 2, 120.0, [10, 12])
    assert ("U4", "S1") not in cases


def test_score_is_the_weighted_sum_of_the_signals(settings: Settings) -> None:
    cases = settings.detection_dir / fragmentation.CASES_NAME
    row = duckdb.sql(
        f"""
        select exceso_sobre_umbral, ordenes_mismo_dia, cercania_al_tope, montos_identicos,
               cantidad_ordenes, score
        from '{cases}' where buyer_unit_code = 'U3'
        """
    ).fetchone()

    assert row is not None
    assert row[:5] == pytest.approx((0.05, 1.0, 0.0, 1.0, 1 / 9))
    assert row[5] == pytest.approx(0.25 * 0.05 + 0.25 * 1 + 0.15 * 1 + 0.10 / 9)


def test_dossier_carries_orders_rule_signals_and_disclaimer(settings: Settings) -> None:
    case_id = str(_cases(settings)[("U2", "S1")][4])

    dossier = dossiers.build(settings, RULES, case_id)

    assert dossier is not None
    assert dossier["regla"]["version"] == 1
    assert dossier["regla"]["umbral_utm"] == 30
    assert [order["codigo"] for order in dossier["ordenes"]] == ["7-AG25", "8-AG25"]
    assert dossier["resumen"]["proveedor"]["nombre"] == "Proveedor S1"
    assert sum(signal["aporte"] for signal in dossier["senales"]) == pytest.approx(
        dossier["score"], abs=1e-3
    )
    assert {item["estado"] for item in dossier["atenuantes"]} == {dossiers.PENDING}
    assert dossier["advertencia"] == dossiers.DISCLAIMER
    page = dossiers.render_markdown(dossier)
    assert "[7-AG25](https://example.test/7)" in page
    assert dossiers.DISCLAIMER in page


def test_dossier_describes_the_graph_neighbourhood_once_the_graph_is_built(
    settings: Settings,
) -> None:
    case_id = dossiers.top_case_ids(settings, 1)[0]
    before = dossiers.build(settings, RULES, case_id)
    assert before is not None and before["vecindario_grafo"] is None
    assert "No disponible" in dossiers.render_markdown(before)

    neighbourhood = {
        "case_id": case_id,
        "orders": 2,
        "quotations": 2,
        "rival_count": 1,
        "rivals": '[{"supplier_code": "S9", "supplier_name": "Otro", "quotations": 2}]',
        "supplier_cases": 3,
        "supplier_buyer_units": 2,
        "buyer_unit_cases": 4,
        "buyer_unit_suppliers": 3,
        "pair_cases": 2,
        "supplier_co_bidders": 5,
        "supplier_community": 7,
        "supplier_community_size": 6,
        "supplier_pagerank_rank": 1,
    }
    path = analytics.write_parquet(
        settings.graph_dir, analytics.CASE_NEIGHBORHOODS_NAME, [neighbourhood]
    )
    try:
        dossier = dossiers.build(settings, RULES, case_id)
    finally:
        path.unlink()

    assert dossier is not None
    graph = dossier["vecindario_grafo"]
    assert graph["casos_del_proveedor"] == 3
    assert graph["principales_otros_proveedores"][0]["nombre"] == "Otro"
    page = dossiers.render_markdown(dossier)
    assert "Otro (código S9): 2 cotización(es) del caso." in page
    assert "no indican coordinación" in page


def test_unknown_case_has_no_dossier(settings: Settings) -> None:
    assert dossiers.build(settings, RULES, "FRAG-000000000000") is None


def test_top_cases_and_written_files(settings: Settings) -> None:
    top = dossiers.top_case_ids(settings, 2)

    written = dossiers.write(settings, RULES, top)

    assert len(top) == 2
    assert all(path.exists() and path.with_suffix(".md").exists() for path in written)


def test_without_order_lines_no_case_is_a_priority(settings: Settings) -> None:
    rows = duckdb.sql(
        f"""
        select count(*), count(identical_orders), count(*) filter (is_priority)
        from '{settings.detection_dir / fragmentation.CASES_NAME}'
        """
    ).fetchone()

    # The cases are found from gold alone; comparing orders needs the silver lines.
    assert rows is not None and rows[0] > 0
    assert rows[1:] == (0, 0)
