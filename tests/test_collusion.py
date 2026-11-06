from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import collusion

START = datetime(2025, 3, 1, 9, 0)
Bid = tuple[str, float, bool]


def _process(
    number: int, unit: str, bids: list[Bid], rubro: str = "Salud"
) -> list[tuple[object, ...]]:
    code = f"{unit}-{number}-COT25"
    published = START + timedelta(days=number)
    return [
        (code, supplier, f"Proveedor {supplier}", amount, amount if won else None, won, published,
         unit, rubro)
        for supplier, amount, won in bids
    ]  # fmt: skip


def _bids() -> list[tuple[object, ...]]:
    rows: list[tuple[object, ...]] = []
    # LOSER quotes 12 times next to WINNER and never wins; MIXED wins once.
    for number in range(12):
        mixed_wins = number == 11
        rows += _process(
            number,
            "U1",
            [("WINNER", 100, not mixed_wins), ("LOSER", 150, False), ("MIXED", 200, mixed_wins)],
        )
    # TURN_A and TURN_B take turns; BLOCK_A and BLOCK_B win five in a row each.
    for number in range(10):
        a_wins = number % 2 == 0
        rows += _process(
            100 + number, "U1", [("TURN_A", 100, a_wins), ("TURN_B", 150, not a_wins)], "Aseo"
        )
        first_half = number < 5
        rows += _process(
            200 + number, "U2", [("BLOCK_A", 100, first_half), ("BLOCK_B", 103, not first_half)]
        )
    rows += _process(300, "U2", [("P1", 1000, True), ("P2", 1001, False), ("P3", 1002, False)])
    rows += _process(301, "U2", [("P1", 100, False), ("P4", 150, True)])
    rows += _process(302, "U2", [("P5", 500, True)])
    # Outside the baseline: same patterns, never reported.
    rows += _process(400, "U9", [("P6", 1000, False), ("P7", 1000, False), ("P8", 2000, True)])
    return rows


@pytest.fixture(scope="module")
def detection_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    settings = Settings(data_dir=tmp_path_factory.mktemp("data"))
    settings.gold_dir.mkdir(parents=True)
    con = duckdb.connect()
    con.execute(
        """
        create table bids (
            quotation_code varchar, supplier_code varchar, supplier_name varchar,
            lowest_bid_clp double, selected_bid_clp double, is_selected boolean,
            published_at timestamp, buyer_unit_code varchar, main_rubro_n1 varchar
        )
        """
    )
    con.executemany("insert into bids values (?, ?, ?, ?, ?, ?, ?, ?, ?)", _bids())
    con.execute(
        f"copy (select *, supplier_code || '-K' as supplier_rut from bids) "
        f"to '{settings.gold_dir / collusion.BIDS_NAME}'"
    )
    screens = collusion.load_screens(Path("rules")).model_copy(
        update={"linea_base": collusion.Baseline(unidades_de_compra=["U1", "U2"])}
    )

    summary = collusion.detect(settings, screens)

    assert (summary.screens, summary.quotations) == ("colusion_compra_agil@v1", 35)
    return settings.detection_dir


def _rows(directory: Path, name: str, columns: str) -> list[tuple[object, ...]]:
    return duckdb.sql(f"select {columns} from '{directory / name}.parquet'").fetchall()


def test_cover_bids_need_many_losses_next_to_the_same_winner(detection_dir: Path) -> None:
    columns = "supplier_code, winner_code, quotations_together, winner_wins, supplier_wins"
    rows = _rows(detection_dir, "collusion_cover_bids", columns)

    assert rows == [("LOSER", "WINNER", 12, 11, 0)]
    chance = _rows(detection_dir, "collusion_cover_bids", "chance_of_no_win")[0][0]
    assert chance == pytest.approx((2 / 3) ** 12)


def test_rotation_needs_more_alternation_than_the_win_rates_explain(detection_dir: Path) -> None:
    columns = "supplier_a, supplier_b, wins_a, wins_b, alternation, expected_alternation"
    rows = _rows(detection_dir, "collusion_winner_rotation", columns)

    assert rows == [("TURN_A", "TURN_B", 5, 5, 1.0, 0.5)]


def test_close_bids_are_processes_with_almost_no_spread(detection_dir: Path) -> None:
    rows = _rows(detection_dir, "collusion_close_bids", "quotation_code, bidders, repeated_amounts")

    assert rows == [("U2-300-COT25", 3, 0)]


def test_lowest_price_not_selected_needs_a_premium(detection_dir: Path) -> None:
    columns = "quotation_code, selected_supplier_code, lowest_bid_clp, selected_bid_clp, premium"
    rows = _rows(detection_dir, "collusion_lowest_price_not_selected", columns)

    # MIXED won once at twice the lowest bid; BLOCK_B's 3 % premium is under the minimum.
    assert rows == [
        ("U1-11-COT25", "MIXED", 100.0, 200.0, 1.0),
        ("U1-101-COT25", "TURN_B", 100.0, 150.0, 0.5),
        ("U1-103-COT25", "TURN_B", 100.0, 150.0, 0.5),
        ("U1-105-COT25", "TURN_B", 100.0, 150.0, 0.5),
        ("U1-107-COT25", "TURN_B", 100.0, 150.0, 0.5),
        ("U1-109-COT25", "TURN_B", 100.0, 150.0, 0.5),
        ("U2-301-COT25", "P4", 100.0, 150.0, 0.5),
    ]


def test_baselines_describe_each_product_class(detection_dir: Path) -> None:
    columns = "main_rubro_n1, quotations, single_bidder, contested, close_bids"
    rows = _rows(detection_dir, "collusion_baselines", columns)

    assert rows == [("Salud", 25, 1, 24, 1), ("Aseo", 10, 0, 10, 0)]


def test_every_row_names_the_screen_version(detection_dir: Path) -> None:
    for name in ("collusion_cover_bids", "collusion_baselines"):
        versions = _rows(detection_dir, name, "distinct screen_id, screen_version")
        assert versions == [("colusion_compra_agil", 1)]
