import csv
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.reports import review

HEADER = ["caso", *review.REVIEW_COLUMNS, "estrato", "score"]


def _sample(path: Path, rows: list[tuple[str, str, str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for case, verdict, stratum in rows:
            writer.writerow([case, verdict, "", "", "", "", stratum, "0,7"])
    return path


def test_wilson_interval_is_sound_with_few_cases() -> None:
    low, high = review.wilson(7, 10)
    assert (round(low, 2), round(high, 2)) == (0.40, 0.89)
    assert review.wilson(0, 10)[0] == 0.0
    assert review.wilson(10, 10)[1] == pytest.approx(1.0)
    assert review.wilson(0, 0) == (0.0, 1.0)


def test_score_counts_only_reviewed_cases_per_stratum(tmp_path: Path) -> None:
    path = _sample(
        tmp_path / "muestra.csv",
        [
            ("A", "probable", "agravantes"),
            ("B", "probable", "agravantes"),
            ("C", "explicada", "agravantes"),
            ("D", "", "agravantes"),
            ("E", "indeterminada", "control"),
        ],
    )

    results = {row["stratum"].id: row for row in review.score(path)}

    assert (results["agravantes"]["sampled"], results["agravantes"]["reviewed"]) == (4, 3)
    assert (results["agravantes"]["probable"], results["agravantes"]["explicada"]) == (2, 1)
    assert results["control"]["indeterminada"] == 1
    assert results["un_oferente"]["reviewed"] == 0
    report = review.render_score(list(results.values()))
    assert "| 4 | 3 | 2 | 1 | 0 | 67 % |" in report
    assert "| 0 | 0 | 0 | 0 | 0 | — | — |" in report


def test_unknown_verdicts_are_rejected(tmp_path: Path) -> None:
    path = _sample(tmp_path / "muestra.csv", [("A", "fraude", "control")])

    with pytest.raises(ValueError, match="unknown verdicts"):
        review.score(path)


def test_an_existing_sample_is_never_overwritten(tmp_path: Path) -> None:
    path = _sample(tmp_path / "muestra.csv", [("A", "probable", "control")])

    with pytest.raises(FileExistsError):
        review.write_sample(Settings(_env_file=None, data_dir=tmp_path), path)


def test_signals_compare_the_score_cut_with_the_priority(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    settings.detection_dir.mkdir(parents=True)
    duckdb.sql(
        f"""
        copy (select * from (values ('A', 0.9, true), ('B', 0.7, false), ('C', 0.2, true),
                                    ('D', 0.1, false)) as t(case_id, score, is_priority))
        to '{settings.detection_dir / "fragmentation_cases.parquet"}' (format parquet)
        """
    )
    path = _sample(
        tmp_path / "muestra.csv",
        [
            ("A", "probable", "agravantes"),
            ("B", "explicada", "un_oferente"),
            ("C", "probable", "control"),
            ("D", "probable", "control"),
            ("E", "probable", "ampliada"),
        ],
    )

    by_signal = {row["signal"][:5]: row for row in review.signals(settings, path)}

    assert (by_signal["Score"]["marked"], by_signal["Score"]["hits"]) == (2, 1)
    assert (by_signal["Score"]["rest"], by_signal["Score"]["rest_hits"]) == (2, 2)
    assert (by_signal["Órden"]["marked"], by_signal["Órden"]["hits"]) == (2, 2)
    report = review.render_score(review.score(path), review.signals(settings, path))
    assert "| 2 | 2 (100 %) |" in report


def test_the_priority_sample_is_scored_by_its_own_two_groups(tmp_path: Path) -> None:
    path = _sample(
        tmp_path / "muestra-2.csv",
        [
            ("A", "probable", "prioritario"),
            ("B", "explicada", "prioritario"),
            ("C", "probable", "no_prioritario"),
        ],
    )

    results = review.score(path)

    assert [row["stratum"].id for row in results] == ["prioritario", "no_prioritario"]
    assert (results[0]["reviewed"], results[0]["probable"]) == (2, 1)
    report = review.render_score(results, sample_path=path)
    assert report.startswith("# Resultado de la segunda revisión")


def test_an_unknown_sample_design_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown design"):
        review.write_sample(
            Settings(_env_file=None, data_dir=tmp_path), tmp_path / "m.csv", design="x"
        )
