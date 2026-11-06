"""The pile-up report over a synthetic order fact."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.rules import load_rules
from cl_procurement_integrity.dossiers.build import DISCLAIMER
from cl_procurement_integrity.reports import bunching

RULES = load_rules(Path("rules"))
OLD, NEW = RULES


def _orders() -> list[tuple[object, ...]]:
    rows: list[tuple[object, ...]] = []

    def add(count: int, utm: float, day: date, unit: str = "U1", status: str = "Aceptada") -> None:
        for _ in range(count):
            rows.append((len(rows) + 1, "AG", day, utm, None, status, unit))

    before, after = date(2024, 6, 1), date(2025, 6, 1)
    # Cap of 30: 40 orders right under it against 10 in each of the four bands before.
    add(40, 29.5, before)
    for utm in (23.0, 24.5, 26.0, 27.5):
        add(10, utm, before)
    # Cap of 100: the old band is flat now and the pile-up sits under 100.
    for utm in (23.0, 24.5, 26.0, 27.5, 29.5):
        add(10, utm, after)
    add(60, 99.0, after)
    for utm in (77.0, 82.0, 87.0, 92.0):
        add(20, utm, after)
    # A second organisation with no pile-up, and orders the rule leaves out.
    for utm in (77.0, 82.0, 87.0, 92.0, 99.0):
        add(40, utm, after, unit="U2")
    add(500, 99.0, after, status="Cancelacion solicitada")
    add(5, 101.0, after)
    return rows


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    result = Settings(_env_file=None, data_dir=tmp_path_factory.mktemp("data"))
    result.gold_dir.mkdir(parents=True)
    result.detection_dir.mkdir(parents=True)
    con = duckdb.connect()
    con.execute(
        """
        create table fact (order_id bigint, order_type varchar, sent_date date,
                           total_amount_utm double, cancelled_date date, status varchar,
                           buyer_unit_code varchar)
        """
    )
    con.executemany("insert into fact values (?, ?, ?, ?, ?, ?, ?)", _orders())
    con.execute(f"copy fact to '{result.gold_dir / 'fct_purchase_orders.parquet'}'")
    con.execute(
        f"""
        copy (select * from (values ('U1', 'Organismo Uno', 'Salud'),
                                    ('U2', 'Organismo Dos', 'Municipalidades'))
                     as units(buyer_unit_code, buyer_org_name, buyer_sector))
        to '{result.gold_dir / "dim_buyer_units.parquet"}'
        """
    )
    # Fifteen of the orders right under the cap of 100 belong to a case.
    con.execute(
        f"""
        copy (select order_id from fact
              where total_amount_utm = 99 and buyer_unit_code = 'U1' and status = 'Aceptada'
              limit 15)
        to '{result.detection_dir / "fragmentation_case_orders.parquet"}'
        """
    )
    con.close()
    return result


def test_pile_up_compares_the_last_band_with_the_four_before_it(settings: Settings) -> None:
    con = bunching._connect(settings)

    under_new = bunching.pile_up(bunching.band_counts(con, NEW, NEW))
    under_old = bunching.pile_up(bunching.band_counts(con, OLD, OLD))
    old_band_now = bunching.pile_up(bunching.band_counts(con, OLD, NEW))

    # Cancelled orders and orders over the cap are not counted.
    assert (under_new.top, under_new.expected) == (100, 60.0)
    assert under_new.ratio == pytest.approx(5 / 3)
    assert (under_old.top, under_old.ratio) == (40, 4.0)
    assert old_band_now.ratio == 1.0


def test_organisations_are_ranked_by_their_own_pile_up(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bunching, "MIN_ORDERS", 100)
    con = bunching._connect(settings)

    ranked = bunching.organisations(con, NEW)

    assert [(row["buyer_org_name"], row["top"], row["reference"]) for row in ranked] == [
        ("Organismo Uno", 60, 80),
        ("Organismo Dos", 40, 160),
    ]


def test_report_shows_the_pile_up_moving_with_the_cap(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(bunching, "MIN_ORDERS", 100)

    report = bunching.write(settings, RULES, tmp_path / "tope.md").read_text(encoding="utf-8")

    assert DISCLAIMER in report
    assert "100 órdenes de Compra Ágil están entre 95,0 y 100,0 UTM" in report
    assert (
        "| Entre 28,5 y 30,0 | 40 órdenes, 4,0 veces lo esperado "
        "| 10 órdenes, 1,0 veces lo esperado |"
    ) in report
    assert "| Entre 95,0 y 100,0 | no permitida | 100 órdenes, 1,7 veces lo esperado |" in report
    assert "| Organismo Uno | Salud | 60 | 20 | 3,0 |" in report
    assert "15 (15 %) forman parte de algún caso" in report


def test_charts_are_written_once_per_language(settings: Settings, tmp_path: Path) -> None:
    written = bunching.write_charts(settings, RULES, tmp_path)

    assert [path.name for path in written] == ["bunching-100-utm.svg", "bunching-100-utm.es.svg"]
    english, spanish = (path.read_text(encoding="utf-8") for path in written)
    assert english.startswith("<svg") and spanish.startswith("<svg")
    # The band under the cap is labelled and the expected count is drawn.
    assert ">100</text>" in english
    assert "expected from the 4 previous bands: 60" in english
    assert "esperado según las 4 bandas anteriores: 60" in spanish
