"""How Compra Ágil orders pile up just under the cap, as one Markdown report.

Order amounts are split into bands of 5 % of the cap. With no cap in play, the band
right under it would hold about as many orders as the bands before it; the report
compares the two, for every version of the rule and for each buyer organisation. A
pile-up says purchases are being sized to the cap. It does not say which orders, or
why: that is what the cases are for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import CASE_ORDERS_NAME, FACT_NAME
from cl_procurement_integrity.detection.rules import Rule
from cl_procurement_integrity.dossiers.build import DISCLAIMER, number
from cl_procurement_integrity.sql import literal

# Width of a band, as a share of the cap.
BAND = 0.05
# Bands before the last one that say how many orders to expect in it.
REFERENCE_BANDS = 4
# Bands shown in the distribution, counted back from the cap.
SHOWN_BANDS = 10
# Orders an organisation needs in the compared bands to be ranked.
MIN_ORDERS = 150
TOP_ORGANISATIONS = 20
_OPEN_END = date(9999, 12, 31)

Row = dict[str, Any]


@dataclass(frozen=True)
class PileUp:
    """Orders in the band right under a cap against the bands before it."""

    top: int
    reference: int

    @property
    def expected(self) -> float:
        return self.reference / REFERENCE_BANDS

    @property
    def ratio(self) -> float | None:
        return self.top / self.expected if self.reference else None


def _connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    gold = settings.gold_dir
    con.execute(f"create view fact as select * from read_parquet({literal(gold / FACT_NAME)})")
    con.execute(
        "create view units as select * from "
        f"read_parquet({literal(gold / 'dim_buyer_units.parquet')})"
    )
    return con


# The band of each order of the rule's kind sent while `period` was in force: 0 is the
# band right under `cap`, 1 the one before it. Orders over the cap have no band.
_BANDS_SQL = """
select
    fact.*,
    least(floor(($cap - total_amount_utm) / ($cap * $band)), $shown)::int as band
from fact
where order_type = $order_type
    and sent_date between $valid_from and $valid_to
    and total_amount_utm > 0
    and total_amount_utm <= $cap
    and cancelled_date is null
    and not list_contains($excluded_statuses, status)
"""


def _parameters(rule: Rule, period: Rule) -> Row:
    return {
        "cap": rule.umbral_utm,
        "band": BAND,
        "shown": SHOWN_BANDS,
        "order_type": rule.parametros.tipo_orden,
        "valid_from": period.vigente_desde,
        "valid_to": period.vigente_hasta or _OPEN_END,
        "excluded_statuses": rule.parametros.estados_excluidos,
    }


def band_counts(con: duckdb.DuckDBPyConnection, rule: Rule, period: Rule) -> dict[int, int]:
    """Orders per band under the cap of `rule`, among those sent during `period`."""
    rows = con.execute(
        f"select band, count(*) from ({_BANDS_SQL}) where band < $shown group by band",
        _parameters(rule, period),
    ).fetchall()
    return {int(band): int(count) for band, count in rows}


def pile_up(counts: dict[int, int]) -> PileUp:
    reference = sum(counts.get(band, 0) for band in range(1, REFERENCE_BANDS + 1))
    return PileUp(counts.get(0, 0), reference)


def organisations(con: duckdb.DuckDBPyConnection, rule: Rule) -> list[Row]:
    """Pile-up per buyer organisation with enough orders, strongest first."""
    cursor = con.execute(
        f"""
        select
            trim(units.buyer_org_name) as buyer_org_name,
            any_value(units.buyer_sector) as buyer_sector,
            count(*) filter (band = 0) as top,
            count(*) filter (band > 0) as reference
        from ({_BANDS_SQL}) as orders
        inner join units using (buyer_unit_code)
        where band <= {REFERENCE_BANDS}
        group by 1
        having count(*) >= {MIN_ORDERS} and count(*) filter (band > 0) > 0
        order by top / (reference / {REFERENCE_BANDS}) desc, buyer_org_name
        """,
        _parameters(rule, rule),
    )
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def top_band_in_cases(settings: Settings, con: duckdb.DuckDBPyConnection, rule: Rule) -> int:
    """Orders of the band right under the cap that belong to a case of the rule."""
    case_orders = settings.detection_dir / CASE_ORDERS_NAME
    if not case_orders.exists():
        return 0
    row = con.execute(
        f"""
        select count(*)
        from ({_BANDS_SQL}) as orders
        where band = 0
            and order_id in (select order_id from read_parquet({literal(case_orders)}))
        """,
        _parameters(rule, rule),
    ).fetchone()
    assert row is not None
    return int(row[0])


def _band_label(cap: float, band: int) -> str:
    low, high = cap * (1 - BAND * (band + 1)), cap * (1 - BAND * band)
    return f"{number(low, 1)} y {number(high, 1)}"


def _ratio(value: float | None) -> str:
    return "sin datos" if value is None else f"{number(value, 1)} veces"


def _period(rule: Rule) -> str:
    start = rule.vigente_desde.strftime("%d-%m-%Y")
    end = rule.vigente_hasta.strftime("%d-%m-%Y") if rule.vigente_hasta else "hoy"
    return f"{start} a {end}"


def render(settings: Settings, rules: list[Rule]) -> str:
    """The report as Markdown. `rules` are the versions of one rule, oldest first."""
    rules = sorted(rules, key=lambda rule: rule.vigente_desde)
    current = rules[-1]
    con = _connect(settings)
    try:
        counts = band_counts(con, current, current)
        now = pile_up(counts)
        in_cases = top_band_in_cases(settings, con, current)
        ranked = organisations(con, current)
        # Every cap measured in every period: the pile-up should sit only under the cap
        # that was in force.
        moves = [[pile_up(band_counts(con, rule, period)) for period in rules] for rule in rules]
    finally:
        con.close()

    cap = current.umbral_utm
    top_label = _band_label(cap, 0)
    lines = [
        "# Órdenes de Compra Ágil justo bajo el tope",
        "",
        "Fuente de los datos: Dirección ChileCompra. Se reproduce con "
        "`uv run cpi report-bunching`.",
        "",
        f"> {DISCLAIMER}",
        "",
        "## 1. Resumen",
        "",
        f"Con el tope de {number(cap)} UTM, {number(now.top)} órdenes de Compra Ágil están "
        f"entre {top_label} UTM. Las cuatro bandas anteriores del mismo ancho tienen en "
        f"promedio {number(now.expected)} cada una: la banda pegada al tope tiene "
        f"{_ratio(now.ratio)} lo que tendría si siguiera esa tendencia, unas "
        f"{number(now.top - now.expected)} órdenes de más.",
        "",
        "El amontonamiento sigue al tope: estaba bajo las 30 UTM mientras ese fue el límite y "
        "pasó a estar bajo las 100 UTM cuando la norma cambió. Es un patrón compatible con "
        "compras ajustadas al tope; no identifica órdenes ni acredita fragmentación.",
        "",
        "## 2. Cómo se mide",
        "",
        f"- Órdenes de tipo `{current.parametros.tipo_orden}`, no canceladas, por el total con "
        "impuestos convertido a UTM del mes de envío: el mismo monto que usa la regla.",
        f"- El rango bajo el tope se divide en bandas de {number(100 * BAND)} % del tope.",
        f"- Lo esperado en la última banda es el promedio de las {REFERENCE_BANDS} anteriores. "
        "Es una referencia simple: supone que, sin tope, la cantidad de órdenes no cambiaría "
        "bruscamente de una banda a la siguiente.",
        "",
        "## 3. El amontonamiento sigue al tope",
        "",
        "Cada fila mide la misma banda en los dos períodos. Sobre el tope vigente no puede "
        "haber órdenes de Compra Ágil, así que la banda de un tope mayor no existe antes de "
        "que rija.",
        "",
        "| Banda (UTM) | "
        + " | ".join(f"Tope {number(r.umbral_utm)} UTM ({_period(r)})" for r in rules)
        + " |",
        "|---|" + "---|" * len(rules),
    ]
    for rule, measures in zip(rules, moves, strict=True):
        cells = []
        for period, measured in zip(rules, measures, strict=True):
            if rule.umbral_utm > period.umbral_utm:
                cells.append("no permitida")
            else:
                cells.append(
                    f"{number(measured.top)} órdenes, {_ratio(measured.ratio)} lo esperado"
                )
        lines.append(f"| Entre {_band_label(rule.umbral_utm, 0)} | " + " | ".join(cells) + " |")

    largest = max(counts.values(), default=1)
    lines += [
        "",
        f"## 4. Distribución bajo el tope de {number(cap)} UTM",
        "",
        "| Banda (UTM) | Órdenes | |",
        "|---|---|---|",
    ]
    for band in range(SHOWN_BANDS - 1, -1, -1):
        count = counts.get(band, 0)
        bar = "█" * round(30 * count / largest)
        lines.append(f"| Entre {_band_label(cap, band)} | {number(count)} | {bar} |")

    lines += [
        "",
        "## 5. Organismos",
        "",
        f"Organismos con al menos {MIN_ORDERS} órdenes entre "
        f"{number(cap * (1 - BAND * (REFERENCE_BANDS + 1)))} y {number(cap)} UTM, ordenados por "
        f"cuánto supera la última banda a lo esperado. Se muestran {TOP_ORGANISATIONS} de "
        f"{number(len(ranked))}; en "
        f"{number(sum(row['top'] > row['reference'] / REFERENCE_BANDS for row in ranked))} la "
        "última banda supera lo esperado.",
        "",
        f"| Organismo | Sector | Órdenes entre {top_label} UTM | Esperadas | Veces lo esperado |",
        "|---|---|---|---|---|",
    ]
    for row in ranked[:TOP_ORGANISATIONS]:
        expected = row["reference"] / REFERENCE_BANDS
        lines.append(
            f"| {row['buyer_org_name']} | {row['buyer_sector'] or 'Sin clasificar'} "
            f"| {number(row['top'])} | {number(expected)} | {number(row['top'] / expected, 1)} |"
        )

    lines += [
        "",
        "## 6. Relación con los casos",
        "",
        f"De las {number(now.top)} órdenes entre {top_label} UTM, {number(in_cases)} "
        f"({number(100 * in_cases / now.top if now.top else 0)} %) forman parte de algún caso "
        "de la regla de fragmentación. El resto son órdenes pegadas al tope que no se repiten "
        "con el mismo proveedor y producto dentro de la ventana de la regla.",
        "",
        "## 7. Límites",
        "",
        "- Un tope siempre produce algo de amontonamiento legítimo: una compra que costaría "
        "poco más se negocia o se ajusta para caber, y los presupuestos disponibles suelen "
        "fijarse en cifras redondas.",
        "- La referencia de las bandas anteriores es gruesa. Sirve para comparar organismos "
        "y períodos, no para contar órdenes irregulares.",
        "- Un organismo puede aparecer arriba por un solo tipo de compra recurrente de precio "
        "cercano al tope.",
        "- Los nombres aparecen como los publica ChileCompra.",
        "",
    ]
    return "\n".join(lines)


# Chart text per language: the README is published in English and Spanish.
CHART_TEXT = {
    "en": {
        "title": "Compra Ágil orders per band of {band} % of the {cap} UTM cap",
        "expected": "expected from the 4 previous bands: {value}",
        "axis": "Order total (UTM, taxes included)",
        "source": "Source: Dirección ChileCompra, orders since {since}. "
        "Reproduce with uv run cpi report-bunching.",
        "thousands": ",",
    },
    "es": {
        "title": "Órdenes de Compra Ágil por banda de {band} % del tope de {cap} UTM",
        "expected": "esperado según las 4 bandas anteriores: {value}",
        "axis": "Total de la orden (UTM, con impuestos)",
        "source": "Fuente: Dirección ChileCompra, órdenes desde el {since}. "
        "Se reproduce con uv run cpi report-bunching.",
        "thousands": ".",
    },
}
# Colours of the reference palette: the band under the cap carries the accent, the
# others recede.
_SURFACE, _INK, _INK_SOFT, _MUTED, _ACCENT = (
    "#fcfcfb",
    "#0b0b0b",
    "#52514e",
    "#c9c8c2",
    "#2a78d6",
)


def _count(value: float, language: str) -> str:
    return f"{value:,.0f}".replace(",", CHART_TEXT[language]["thousands"])


def chart(counts: dict[int, int], rule: Rule, language: str = "en") -> str:
    """An SVG column chart of the orders per band under the cap of `rule`."""
    text = CHART_TEXT[language]
    cap = rule.umbral_utm
    expected = pile_up(counts).expected
    width, height = 720, 380
    left, right, top, bottom = 24, 24, 64, 84
    plot_width, plot_height = width - left - right, height - top - bottom
    largest = max(counts.values(), default=1)
    slot = plot_width / SHOWN_BANDS
    bar = min(48.0, slot - 8)

    def y(value: float) -> float:
        return top + plot_height * (1 - value / largest)

    title = text["title"].format(band=number(100 * BAND), cap=number(cap))
    since = rule.vigente_desde.strftime("%d-%m-%Y")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{title}" '
        'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
        f"<title>{title}</title>",
        f'<rect width="{width}" height="{height}" fill="{_SURFACE}"/>',
        f'<text x="{left}" y="30" font-size="16" font-weight="600" fill="{_INK}">{title}</text>',
    ]
    baseline = top + plot_height
    for position, band in enumerate(range(SHOWN_BANDS - 1, -1, -1)):
        count = counts.get(band, 0)
        x = left + position * slot + (slot - bar) / 2
        bar_top = y(count)
        radius = min(4.0, (baseline - bar_top) / 2)
        colour = _ACCENT if band == 0 else _MUTED
        # Rounded at the data end, square at the baseline.
        parts.append(
            f'<path d="M{x:.1f},{baseline:.1f} V{bar_top + radius:.1f} '
            f"Q{x:.1f},{bar_top:.1f} {x + radius:.1f},{bar_top:.1f} "
            f"H{x + bar - radius:.1f} Q{x + bar:.1f},{bar_top:.1f} "
            f'{x + bar:.1f},{bar_top + radius:.1f} V{baseline:.1f} Z" fill="{colour}">'
            f"<title>{_band_label(cap, band)} UTM: {_count(count, language)}</title></path>"
        )
        low = cap * (1 - BAND * (band + 1))
        parts.append(
            f'<text x="{x + bar / 2:.1f}" y="{baseline + 18:.1f}" font-size="12" '
            f'text-anchor="middle" fill="{_INK_SOFT}">{number(low)}–{number(low + cap * BAND)}'
            "</text>"
        )
        if band == 0:
            parts.append(
                f'<text x="{x + bar / 2:.1f}" y="{bar_top - 8:.1f}" font-size="13" '
                f'font-weight="600" text-anchor="middle" fill="{_INK}">'
                f"{_count(count, language)}</text>"
            )
    line_y = y(expected)
    start = left + (SHOWN_BANDS - 1 - REFERENCE_BANDS) * slot
    parts += [
        f'<line x1="{start:.1f}" x2="{left + plot_width:.1f}" y1="{line_y:.1f}" '
        f'y2="{line_y:.1f}" stroke="{_INK}" stroke-width="2" stroke-dasharray="6 4"/>',
        f'<text x="{start:.1f}" y="{line_y - 8:.1f}" font-size="12" fill="{_INK}">'
        + text["expected"].format(value=_count(expected, language))
        + "</text>",
        f'<line x1="{left}" x2="{left + plot_width}" y1="{baseline:.1f}" y2="{baseline:.1f}" '
        f'stroke="{_INK_SOFT}" stroke-width="1"/>',
        f'<text x="{left + plot_width / 2:.1f}" y="{baseline + 42:.1f}" font-size="12" '
        f'text-anchor="middle" fill="{_INK_SOFT}">{text["axis"]}</text>',
        f'<text x="{left}" y="{height - 12}" font-size="11" fill="{_INK_SOFT}">'
        + text["source"].format(since=since)
        + "</text>",
        "</svg>",
    ]
    return "\n".join(parts) + "\n"


def write_charts(settings: Settings, rules: list[Rule], folder: Path) -> list[Path]:
    """The chart of the current cap, once per language, in `folder`."""
    current = max(rules, key=lambda rule: rule.vigente_desde)
    con = _connect(settings)
    try:
        counts = band_counts(con, current, current)
    finally:
        con.close()
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for language in CHART_TEXT:
        suffix = "" if language == "en" else f".{language}"
        path = folder / f"bunching-{number(current.umbral_utm)}-utm{suffix}.svg"
        path.write_text(chart(counts, current, language), encoding="utf-8")
        written.append(path)
    return written


def write(settings: Settings, rules: list[Rule], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(settings, rules), encoding="utf-8")
    return path
