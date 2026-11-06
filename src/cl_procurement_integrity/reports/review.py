"""A stratified sample of cases for manual review, and the confidence it yields.

The lists say which cases look most like purchase splitting; only the documents of each
purchase say whether they were. A reviewer opens the orders of each sampled case in
Mercado Público, reads the attachments and labels the case. The share of cases labelled
as probable splitting in each stratum, with its margin of error, is the precision of
that list. A control stratum of low-scoring cases shows how often the label turns up
when the rule is weak.
"""

from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import classification
from cl_procurement_integrity.detection.fragmentation import (
    CASE_ORDERS_NAME,
    CASES_NAME,
    SUPPLIER_PREFIX,
)
from cl_procurement_integrity.dossiers.build import number
from cl_procurement_integrity.reports import cases as case_report
from cl_procurement_integrity.sql import literal

SAMPLE_PATH = Path("docs/validacion/muestra-revision.csv")
RESULT_PATH = Path("docs/validacion/resultado-revision.md")
# Second sample: the priority against the rest of the score cut, drawn at random within
# each group and without conditioning on quotations, so each share estimates precision.
PRIORITY_SAMPLE_PATH = Path("docs/validacion/muestra-revision-2.csv")
PRIORITY_RESULT_PATH = Path("docs/validacion/resultado-revision-2.md")
PRIORITY_PER_STRATUM = 20
PRIORITY_FIRST_BATCH = 10
PRIORITY_SEED = "2026-11-03"
DESIGNS = ("estratos", "prioridad")
PER_STRATUM = 10
# The first cases of each stratum make up batch 1, reviewed first: enough to compare
# strata; the rest of the sample narrows the intervals later.
FIRST_BATCH = 4
SEED = "2026-10-14"
VERDICTS = ("probable", "explicada", "indeterminada")
# Columns the reviewer fills in.
REVIEW_COLUMNS = ("veredicto", "motivo", "documentos_revisados", "revisor", "fecha_revision")
# The score cut used by the lists before the review.
SCORE_CUT = 0.6
# z for a 95 % interval.
Z = 1.96

Row = dict[str, Any]


@dataclass(frozen=True)
class Stratum:
    id: str
    description: str


STRATA = (
    Stratum("agravantes", "Solicitudes idénticas el mismo día, con agravantes"),
    Stratum("sin_explicacion", "Solicitudes idénticas el mismo día, sin explicación visible"),
    Stratum("un_oferente", "Un solo oferente y presupuestos en el tope, sin solicitudes idénticas"),
    Stratum("ampliada", "Solo en la regla ampliada (mismo proveedor, productos distintos)"),
    Stratum("control", "Control: casos de la regla principal con score bajo 0,6"),
)

PRIORITY_STRATA = (
    Stratum("prioritario", "Prioritarios (`is_priority`), con cualquier score"),
    Stratum("no_prioritario", "Score de 0,6 o más, no prioritarios"),
)


def _rank(case_id: str, seed: str = SEED) -> str:
    """A fixed pseudo-random order, so the same sample comes out every time."""
    return hashlib.md5(f"{seed}{case_id}".encode()).hexdigest()


def _pick(rows: list[Row], size: int, seed: str = SEED) -> list[Row]:
    return sorted(rows, key=lambda row: _rank(row["case_id"], seed))[:size]


def _orders(settings: Settings, path: Path, case_ids: list[str]) -> dict[str, list[Row]]:
    cursor = duckdb.execute(
        f"""
        select case_id, order_code, order_url, sent_date, total_amount_utm
        from read_parquet({literal(path)})
        where list_contains(?, case_id)
        order by case_id, sent_date, order_code
        """,
        [case_ids],
    )
    found: dict[str, list[Row]] = {}
    for case_id, code, url, sent, utm in cursor.fetchall():
        found.setdefault(case_id, []).append({"code": code, "url": url, "sent": sent, "utm": utm})
    return found


def _wider_only(settings: Settings, rule_version: int) -> list[Row]:
    """Cases of the wider rule (tope vigente) none of whose orders is in a main-rule case."""
    detection, gold = settings.detection_dir, settings.gold_dir
    cursor = duckdb.execute(
        f"""
        select cases.case_id, cases.score, cases.order_count, cases.total_amount_utm,
            cases.first_sent_date, cases.last_sent_date, cases.main_product_name,
            trim(units.buyer_org_name) as buyer_org_name, suppliers.supplier_name
        from read_parquet({literal(detection / f"{SUPPLIER_PREFIX}_cases.parquet")}) as cases
        left join read_parquet({literal(gold / "dim_buyer_units.parquet")}) as units
            using (buyer_unit_code)
        left join read_parquet({literal(gold / "dim_suppliers.parquet")}) as suppliers
            using (supplier_code)
        where cases.rule_version = ?
            and not exists (
                select 1
                from read_parquet({literal(detection / f"{SUPPLIER_PREFIX}_case_orders.parquet")})
                    as wide
                inner join read_parquet({literal(detection / CASE_ORDERS_NAME)}) as main
                    using (order_id)
                where wide.case_id = cases.case_id
            )
        """,
        [rule_version],
    )
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def draw(settings: Settings, *, rule_version: int = 2, size: int = PER_STRATUM) -> list[Row]:
    """The sample: `size` cases per stratum, in a fixed order."""
    scored = case_report.scored_cases(settings, min_score=0.0, rule_version=rule_version)
    split = [case for case in scored if case["quotations"] and case_report.is_split(case)]
    pools = {
        "agravantes": [
            case for case in split if case_report.reading(case) == case_report.AGGRAVATED
        ],
        "sin_explicacion": [
            case for case in split if case_report.reading(case) == case_report.UNEXPLAINED
        ],
        "un_oferente": [
            case
            for case in scored
            if case["complete"] and case_report.is_strong(case) and not case_report.is_split(case)
        ],
        "control": [case for case in scored if case["score"] < 0.6],
    }
    sample: list[Row] = []
    for stratum in STRATA:
        if stratum.id == "ampliada":
            picked = _pick(_wider_only(settings, rule_version), size)
            path = settings.detection_dir / f"{SUPPLIER_PREFIX}_case_orders.parquet"
        else:
            picked = _pick(pools[stratum.id], size)
            path = settings.detection_dir / CASE_ORDERS_NAME
        orders = _orders(settings, path, [case["case_id"] for case in picked])
        for position, case in enumerate(picked):
            batch = 1 if position < FIRST_BATCH else 2
            sample.append(
                {"stratum": stratum.id, "batch": batch, **case, "orders": orders[case["case_id"]]}
            )
    return sample


def _sampled_before(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as handle:
        return {row["caso"] for row in csv.DictReader(handle)}


def draw_priority(
    settings: Settings,
    *,
    rule_version: int = 2,
    size: int = PRIORITY_PER_STRATUM,
    exclude: set[str] | None = None,
) -> list[Row]:
    """`size` priority cases and `size` cases at or above the score cut that are not a
    priority, at random within each group. Cases in `exclude` (an earlier sample) are
    left out so no case is reviewed twice."""
    scored = case_report.scored_cases(settings, min_score=0.0, rule_version=rule_version)
    priority = {
        str(row[0])
        for row in duckdb.execute(
            f"""
            select case_id from read_parquet({literal(settings.detection_dir / CASES_NAME)})
            where rule_version = ? and coalesce(is_priority, false)
            """,
            [rule_version],
        ).fetchall()
    }
    skipped = exclude or set()
    pools = {
        "prioritario": [case for case in scored if case["case_id"] in priority],
        "no_prioritario": [
            case
            for case in scored
            if case["case_id"] not in priority and case["score"] >= SCORE_CUT
        ],
    }
    sample: list[Row] = []
    for stratum in PRIORITY_STRATA:
        pool = [case for case in pools[stratum.id] if case["case_id"] not in skipped]
        picked = _pick(pool, size, PRIORITY_SEED)
        path = settings.detection_dir / CASE_ORDERS_NAME
        orders = _orders(settings, path, [case["case_id"] for case in picked])
        for position, case in enumerate(picked):
            batch = 1 if position < PRIORITY_FIRST_BATCH else 2
            sample.append(
                {"stratum": stratum.id, "batch": batch, **case, "orders": orders[case["case_id"]]}
            )
    return sample


def write_sample(
    settings: Settings, path: Path = SAMPLE_PATH, *, design: str = "estratos", **options: Any
) -> Path:
    """Write the sample as a CSV to fill in. Never overwrites labels already written.
    `estratos` is the first sample (five strata); `prioridad` the priority against the
    rest of the score cut, leaving out the cases of the first sample."""
    if design not in DESIGNS:
        raise ValueError(f"unknown design {design!r}; use one of {DESIGNS}")
    if path.exists():
        raise FileExistsError(f"{path} exists and may hold review labels; move it first")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        # Stratum and score go last and the rows are shuffled within each batch: the
        # reviewer should label each case without knowing which list it came from.
        writer.writerow(
            [
                "tanda", "caso", "organismo", "proveedor", "producto_principal", "ordenes",
                "suma_utm", "fechas", "enlaces", *REVIEW_COLUMNS, "estrato", "score",
            ]
        )  # fmt: skip
        if design == "prioridad":
            drawn = draw_priority(settings, exclude=_sampled_before(SAMPLE_PATH), **options)
        else:
            drawn = draw(settings, **options)
        sample = sorted(drawn, key=lambda case: (case["batch"], _rank(case["case_id"])))
        for case in sample:
            orders = case["orders"]
            writer.writerow(
                [
                    case["batch"],
                    case["case_id"],
                    case["buyer_org_name"],
                    (case["supplier_name"] or "").strip(),
                    case["main_product_name"],
                    " ".join(order["code"] for order in orders),
                    number(case["total_amount_utm"], 1),
                    f"{case['first_sent_date']} a {case['last_sent_date']}",
                    " ".join(order["url"] for order in orders),
                    *([""] * len(REVIEW_COLUMNS)),
                    case["stratum"],
                    number(case["score"], 2),
                ]
            )
    return path


def wilson(hits: int, total: int) -> tuple[float, float]:
    """95 % Wilson interval for a proportion; sound with few cases and with 0 or all."""
    if total == 0:
        return (0.0, 1.0)
    share = hits / total
    centre = share + Z * Z / (2 * total)
    margin = Z * math.sqrt(share * (1 - share) / total + Z * Z / (4 * total * total))
    denominator = 1 + Z * Z / total
    return (max(0.0, (centre - margin) / denominator), min(1.0, (centre + margin) / denominator))


def score(path: Path = SAMPLE_PATH) -> list[Row]:
    """Per stratum: cases reviewed, each verdict, and the share labelled probable."""
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    unknown = {row["veredicto"] for row in rows} - {"", *VERDICTS}
    if unknown:
        raise ValueError(f"unknown verdicts {sorted(unknown)}; use one of {VERDICTS}")
    priority_design = any(row["estrato"] in {s.id for s in PRIORITY_STRATA} for row in rows)
    results = []
    for stratum in PRIORITY_STRATA if priority_design else STRATA:
        reviewed = [row for row in rows if row["estrato"] == stratum.id and row["veredicto"]]
        counts = {
            verdict: sum(row["veredicto"] == verdict for row in reviewed) for verdict in VERDICTS
        }
        low, high = wilson(counts["probable"], len(reviewed))
        results.append(
            {
                "stratum": stratum,
                "sampled": sum(row["estrato"] == stratum.id for row in rows),
                "reviewed": len(reviewed),
                **counts,
                "low": low,
                "high": high,
            }
        )
    return results


def signals(settings: Settings, path: Path = SAMPLE_PATH) -> list[Row]:
    """How often each prioritisation signal was right on the reviewed cases of the main
    rule: the share labelled probable among the cases it marks and among the rest."""
    with path.open(encoding="utf-8") as handle:
        verdicts = {row["caso"]: row["veredicto"] for row in csv.DictReader(handle)}
    cases_path = settings.detection_dir / CASES_NAME
    if not cases_path.exists():
        return []
    rows = duckdb.execute(
        f"""
        select case_id, score, coalesce(is_priority, false)
        from read_parquet({literal(cases_path)})
        where list_contains(?, case_id)
        """,
        [[case for case, verdict in verdicts.items() if verdict]],
    ).fetchall()
    labels = [str(verdicts[case]) for case, _, _ in rows]
    by_score = [float(score) >= SCORE_CUT for _, score, _ in rows]
    by_priority = [bool(priority) for _, _, priority in rows]
    checks = (
        (f"Score de {number(SCORE_CUT, 1)} o más", by_score),
        ("Órdenes idénticas el mismo día, cada una en el tope (`is_priority`)", by_priority),
    )
    results = []
    for label, flags in checks:
        marked = [verdict for verdict, flag in zip(labels, flags, strict=True) if flag]
        rest = [verdict for verdict, flag in zip(labels, flags, strict=True) if not flag]
        hits = marked.count("probable")
        low, high = wilson(hits, len(marked))
        results.append(
            {
                "signal": label,
                "marked": len(marked),
                "hits": hits,
                "low": low,
                "high": high,
                "rest": len(rest),
                "rest_hits": rest.count("probable"),
            }
        )
    return results


_FIRST_INTRO = (
    "La tanda 1 son 4 casos por estrato y la muestra completa 10: con tan pocos casos el "
    "margen es amplio, sirve para comparar estratos, no para dar una cifra exacta."
)
_PRIORITY_INTRO = (
    "Segunda muestra: 20 casos prioritarios (con cualquier score) y 20 con score de 0,6 o "
    "más que no son prioritarios, sorteados al azar dentro de cada grupo, sin exigir "
    "cotizaciones y sin repetir casos de la primera muestra. La tanda 1 son 10 por grupo. "
    "Dentro de cada grupo, la parte probable estima la precisión de ese grupo en la "
    "población de la regla vigente."
)


def levels(settings: Settings, path: Path = SAMPLE_PATH) -> list[Row]:
    """The verdicts of the reviewed main-rule cases in each automatic classification
    level: how often the classification agrees with the manual review."""
    with path.open(encoding="utf-8") as handle:
        verdicts = {row["caso"]: row["veredicto"] for row in csv.DictReader(handle)}
    classes = settings.detection_dir / classification.CLASSES_NAME
    if not classes.exists():
        return []
    found = dict(
        duckdb.execute(
            f"""
            select case_id, classification
            from read_parquet({literal(classes)})
            where list_contains(?, case_id)
            """,
            [[case for case, verdict in verdicts.items() if verdict]],
        ).fetchall()
    )
    results = []
    for level in classification.LEVELS:
        labels = [verdicts[case] for case, found_level in found.items() if found_level == level]
        results.append(
            {"level": level, "cases": len(labels), **{v: labels.count(v) for v in VERDICTS}}
        )
    return results


def render_score(
    results: list[Row],
    signal_rows: list[Row] | None = None,
    sample_path: Path = SAMPLE_PATH,
    level_rows: list[Row] | None = None,
) -> str:
    priority_design = any(row["stratum"] in PRIORITY_STRATA for row in results)
    title = (
        "Resultado de la segunda revisión"
        if priority_design
        else ("Resultado de la revisión manual")
    )
    lines = [
        f"# {title}",
        "",
        "Se regenera con `uv run cpi review-score` a partir de "
        f"`{sample_path}`. Probable es la parte de los casos revisados que el revisor "
        "consideró fragmentación probable después de leer los documentos; el intervalo es "
        "de 95 % (Wilson). " + (_PRIORITY_INTRO if priority_design else _FIRST_INTRO),
        "",
        "| Estrato | Muestra | Revisados | Probable | Explicada | Indeterminada "
        "| Probable (%) | Intervalo 95 % |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in results:
        share = f"{number(100 * row['probable'] / row['reviewed'])} %" if row["reviewed"] else "—"
        interval = (
            f"{number(100 * row['low'])} a {number(100 * row['high'])} %"
            if row["reviewed"]
            else "—"
        )
        lines.append(
            f"| {row['stratum'].description} | {row['sampled']} | {row['reviewed']} "
            f"| {row['probable']} | {row['explicada']} | {row['indeterminada']} "
            f"| {share} | {interval} |"
        )
    if signal_rows:
        lines += [
            "",
            "## Qué señal separa mejor",
            "",
            "Sobre los casos revisados de la regla principal (la regla ampliada no tiene score "
            "en ella). "
            + (
                "Como la muestra no se sortea entre todos los casos, las filas de los demás "
                "no estiman una población."
                if priority_design
                else "La muestra se sorteó por estratos y dos de ellos exigen solicitudes "
                "idénticas, así que estas cifras comparan señales; no son la precisión en "
                "toda la población."
            ),
            "",
            "| Señal | Marcados | Probable entre los marcados | Intervalo 95 % "
            "| Probable entre los demás |",
            "|---|---|---|---|---|",
        ]
        for row in signal_rows:
            marked = (
                f"{row['hits']} ({number(100 * row['hits'] / row['marked'])} %)"
                if row["marked"]
                else "—"
            )
            rest = (
                f"{row['rest_hits']} de {row['rest']} "
                f"({number(100 * row['rest_hits'] / row['rest'])} %)"
                if row["rest"]
                else "—"
            )
            lines.append(
                f"| {row['signal']} | {row['marked']} | {marked} "
                f"| {number(100 * row['low'])} a {number(100 * row['high'])} % | {rest} |"
            )
    if level_rows:
        lines += [
            "",
            "## Clasificación automática contra la revisión",
            "",
            f"Niveles de `{classification.CLASSES_NAME}` (versión {classification.VERSION}) "
            "de los casos revisados de la regla principal. La clasificación usa las mismas "
            "señales que guiaron la revisión, así que mide coherencia con ella, no un acierto "
            "independiente.",
            "",
            "| Nivel | Casos | Probable | Explicada | Indeterminada |",
            "|---|---|---|---|---|",
            *[
                f"| {classification.LEVEL_LABELS[row['level']]} | {row['cases']} "
                f"| {row['probable']} | {row['explicada']} | {row['indeterminada']} |"
                for row in level_rows
            ],
        ]
    return "\n".join([*lines, ""])
