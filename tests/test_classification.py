"""Classification of fragmentation cases over small synthetic detection outputs."""

from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import classification

# (case_id, is_priority)
CASES = [("STRONG", True), ("CAP", False), ("REPEAT", False), ("PATIENT", True), ("NONE", False)]
# (case_id, order_id, quotation_code, identical_same_day, order_key)
CASE_ORDERS = [
    ("STRONG", 1, None, 2, "k1"),
    ("STRONG", 2, None, 2, "k1"),
    ("CAP", 3, "Q3", 1, "k3"),
    ("CAP", 4, None, 1, "k4"),
    ("REPEAT", 5, None, 1, "k5"),
    ("REPEAT", 6, None, 1, "k5"),
    ("PATIENT", 7, None, 2, "k7"),
    ("PATIENT", 8, None, 2, "k7"),
    ("NONE", 9, None, 1, "k9"),
    ("NONE", 10, None, 1, "k10"),
]
# (order_id, order_name, order_description)
TEXTS = [
    (1, "Insumos", "Despachar a bodega"),
    (2, "Insumos", "Adjuntar ficha técnica"),
    (3, "Insumos", "Despachar"),
    (4, "Insumos", "Despachar"),
    (5, "Insumos", "Despachar"),
    (6, "Insumos", "Despachar"),
    (7, "Cirugía paciente A.G.G.", "Despachar"),
    (8, "Cirugía paciente S.O.P.", "Despachar"),
    (9, "Insumos", "Adjuntar ficha técnica"),
    (10, "Insumos", "Adjuntar ficha tecnica"),
]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    settings = Settings(_env_file=None, data_dir=tmp_path)
    for folder in (settings.detection_dir, settings.silver_dir, settings.gold_dir):
        folder.mkdir(parents=True)
    con = duckdb.connect()
    con.execute("create table cases (case_id varchar, rule_version int, threshold_utm double, "
                "is_priority boolean)")  # fmt: skip
    con.executemany("insert into cases values (?, 2, 100, ?)", CASES)
    con.execute(
        "create table case_orders (case_id varchar, order_id bigint, quotation_code varchar, "
        "identical_same_day bigint, order_key varchar)"
    )
    con.executemany("insert into case_orders values (?, ?, ?, ?, ?)", CASE_ORDERS)
    con.execute("create table orders (order_id bigint, order_name varchar, "
                "order_description varchar)")  # fmt: skip
    con.executemany("insert into orders values (?, ?, ?)", TEXTS)
    con.execute(
        """
        create table quotations as
        select 'Q3' as quotation_code, timestamp '2025-05-01 10:00' as published_at,
            'r3' as request_key, 99.0 as budget_utm, false as unit_quantities_only,
            true as mentions_cap
        """
    )
    targets = {
        "cases": settings.detection_dir / "fragmentation_cases.parquet",
        "case_orders": settings.detection_dir / "fragmentation_case_orders.parquet",
        "orders": settings.silver_dir / "orders.parquet",
        "quotations": settings.gold_dir / "fct_quotations.parquet",
    }
    for table, path in targets.items():
        con.execute(f"copy {table} to '{path}' (format parquet)")
    return settings


def _levels(settings: Settings) -> dict[str, tuple[str, list[str]]]:
    path = classification.classify(settings)
    rows = duckdb.sql(f"select case_id, classification, signals from '{path}'").fetchall()
    return {case: (level, signals) for case, level, signals in rows}


def test_each_case_gets_the_level_of_its_strongest_signal(settings: Settings) -> None:
    levels = _levels(settings)

    assert levels["STRONG"][0] == classification.STRONG
    assert "ordenes_identicas_mismo_dia_en_el_tope" in levels["STRONG"][1]
    assert levels["CAP"] == (classification.STRONG, ["texto_nombra_el_tope"])
    assert levels["REPEAT"] == (classification.COMPATIBLE, ["ordenes_identicas_repetidas"])
    assert levels["NONE"] == (classification.INSUFFICIENT, [])


def test_orders_naming_patients_are_explained_but_a_datasheet_is_not(settings: Settings) -> None:
    levels = _levels(settings)

    assert levels["PATIENT"][0] == classification.EXPLAINED
    assert "ordenes_por_paciente" not in levels["NONE"][1]


def test_without_quotations_the_request_signals_are_false(settings: Settings) -> None:
    (settings.gold_dir / "fct_quotations.parquet").unlink()

    levels = _levels(settings)

    assert levels["CAP"] == (classification.INSUFFICIENT, [])
    assert classification.counts(settings)[2][classification.STRONG] == 1
