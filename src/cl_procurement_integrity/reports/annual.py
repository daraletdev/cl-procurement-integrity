"""Compra Ágil purchases of one rubro over a year (Directive 35/2025), as one Markdown report.

The report first measures the directive's own criterion, a unit's yearly Compra Ágil
spending in a rubro, with any supplier, over the cap. It then lists the cases of the
annual rule, the narrower reading with one supplier, and the cases whose orders sit at
the cap. Run `cpi detect` first.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import annual
from cl_procurement_integrity.detection.fragmentation import CASE_ORDERS_NAME
from cl_procurement_integrity.detection.rules import AnnualRule
from cl_procurement_integrity.dossiers.build import DISCLAIMER, number
from cl_procurement_integrity.sql import literal

TOP_CASES = 25
TOP_SECTORS = 8
# Rubro levels compared for the directive's own criterion, widest first.
LEVELS = ("rubro_n1", "rubro_n2", "category_code")
LEVEL_NAMES = {
    "rubro_n1": "rubro de primer nivel",
    "rubro_n2": "rubro de segundo nivel",
    "category_code": "clase de producto (código de 8 dígitos)",
}

Row = dict[str, Any]


def _rows(con: duckdb.DuckDBPyConnection, query: str, params: Any = None) -> list[Row]:
    cursor = con.execute(query, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def directive_criterion(con: duckdb.DuckDBPyConnection, rule: AnnualRule) -> Row:
    """Unit, rubro and year groups whose Compra Ágil spending is over the cap, with any
    supplier, and the share of all spending of the rule's kind that they hold."""
    rows = _rows(
        con,
        f"""
        with groups as (
            select buyer_unit_code, rubro_code, year, sum(rubro_amount_utm) as amount_utm
            from ({annual.order_rubros_sql(rule)})
            group by all
        )
        select
            count(*) as groups,
            count(*) filter (amount_utm > $threshold) as over,
            coalesce(sum(amount_utm), 0) as amount_utm,
            coalesce(sum(amount_utm) filter (amount_utm > $threshold), 0) as over_amount_utm
        from groups
        """,
        {**annual.parameters(rule), "threshold": rule.umbral_utm},
    )
    return rows[0]


def _cases(con: duckdb.DuckDBPyConnection, settings: Settings) -> list[Row]:
    detection = settings.detection_dir
    main_orders = detection / CASE_ORDERS_NAME
    in_main = (
        "case_id in (select case_id from "
        f"read_parquet({literal(detection / annual.CASE_ORDERS_NAME)})"
        f" where order_id in (select order_id from read_parquet({literal(main_orders)})))"
        if main_orders.exists()
        else "false"
    )
    return _rows(
        con,
        f"""
        select
            cases.*,
            {in_main} as in_main_rule,
            trim(units.buyer_unit_name) as buyer_unit_name,
            trim(units.buyer_org_name) as buyer_org_name,
            coalesce(units.buyer_sector, 'Sin clasificar') as buyer_sector,
            trim(suppliers.supplier_name) as supplier_name
        from read_parquet({literal(detection / annual.CASES_NAME)}) as cases
        left join units using (buyer_unit_code)
        left join suppliers using (supplier_code)
        order by cases.amount_utm desc, cases.case_id
        """,
    )


def _connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    annual.connect_sources(con, settings)
    gold = settings.gold_dir
    for view, name in (("units", "dim_buyer_units"), ("suppliers", "dim_suppliers")):
        path = literal(gold / f"{name}.parquet")
        con.execute(f"create view {view} as select * from read_parquet({path})")
    return con


def _share(part: float, whole: float) -> str:
    return f"{number(100 * part / whole if whole else 0)} %"


def _dates(row: Row) -> str:
    return f"{row['first_sent_date']:%d-%m} a {row['last_sent_date']:%d-%m}"


def render(settings: Settings, rule: AnnualRule) -> str:
    con = _connect(settings)
    try:
        criterion = {
            level: directive_criterion(
                con,
                rule.model_copy(
                    update={"parametros": rule.parametros.model_copy(update={"nivel_rubro": level})}
                ),
            )
            for level in LEVELS
        }
        cases = _cases(con, settings)
        last = con.execute(
            "select max(sent_date) from fact where order_type = ? and sent_date >= ?",
            [rule.parametros.tipo_orden, rule.vigente_desde],
        ).fetchone()
    finally:
        con.close()

    rule_cases = [case for case in cases if case["rule_id"] == rule.id]
    priority = [case for case in rule_cases if case["is_priority"]]
    level = rule.parametros.nivel_rubro
    own = criterion[level]
    cap = number(rule.umbral_utm)
    at_cap = number(100 * rule.parametros.cercania_al_tope)
    share = number(100 * rule.parametros.proporcion_prioritaria)
    last_date = last[0] if last and last[0] else None
    until = f"{last_date:%d-%m-%Y}" if last_date else "sin datos"
    years = sorted({case["year"] for case in rule_cases})

    lines = [
        "# Compras ágiles de un mismo rubro en el año",
        "",
        "Fuente de los datos: Dirección ChileCompra. Se reproduce con `uv run cpi detect` y "
        "`uv run cpi report-annual`.",
        "",
        f"> {DISCLAIMER}",
        "",
        "## 1. Resumen",
        "",
        f"La Directiva 35/2025 de ChileCompra, vigente desde el "
        f"{rule.vigente_desde:%d-%m-%Y}, pide que el mecanismo de compra se decida sobre las "
        f"necesidades del año: si lo que una entidad compra en un rubro durante el año supera "
        f"las {cap} UTM, corresponde licitar y no hacer varias compras ágiles.",
        "",
        f"- Medido por unidad de compra y {LEVEL_NAMES[level]}, {number(own['over'])} "
        f"combinaciones de unidad y rubro pasan las {cap} UTM en Compra Ágil desde que rige "
        f"la directiva. Concentran el {_share(own['over_amount_utm'], own['amount_utm'])} de "
        "lo comprado por Compra Ágil en ese período.",
        f"- La regla del proyecto se queda con la parte más estrecha del criterio: un mismo "
        f"proveedor, al menos {rule.parametros.min_ordenes} órdenes en al menos "
        f"{rule.parametros.min_meses} meses distintos. Marca {number(len(rule_cases))} casos "
        f"por {number(sum(case['amount_utm'] for case in rule_cases))} UTM.",
        f"- En {number(len(priority))} de ellos el {share} % o más de las órdenes tienen un total "
        f"de al menos el {at_cap} % del tope: compras recurrentes al mismo proveedor, "
        "ajustadas al tope de cada compra ágil. Es la lista priorizada.",
        "",
        f"Los datos llegan hasta el {until}: el año "
        f"{', '.join(str(year) for year in years) or 'en curso'} está incompleto y sus sumas "
        "solo pueden crecer. Son patrones compatibles con falta de planificación anual o con "
        "fragmentación, que requieren verificación documental.",
        "",
        "## 2. Qué se mide",
        "",
        f"- Órdenes de tipo `{rule.parametros.tipo_orden}` enviadas desde el "
        f"{rule.vigente_desde:%d-%m-%Y}, no canceladas, agrupadas por año calendario.",
        "- Cada orden aporta a cada rubro la parte de su total con impuestos que corresponde "
        "a sus líneas de ese rubro, en UTM del mes de envío. Una orden con productos de dos "
        "rubros cuenta en ambos, por su parte en cada uno.",
        "- La directiva no dice a qué nivel se mide el rubro. La regla usa el más fino del "
        "catálogo de Mercado Público, la clase de producto, que es el que menos junta compras "
        "distintas.",
        "- La directiva habla de la entidad y de cualquier proveedor; la regla exige unidad de "
        "compra y proveedor. Una necesidad repartida entre varios proveedores no queda en la "
        "regla, aunque sí en el criterio de la directiva (sección 3).",
        "",
        "## 3. El criterio de la directiva, tal como está escrito",
        "",
        "Unidad de compra, rubro y año, con cualquier proveedor, cuando la suma pasa el tope. "
        "Cuanto más amplio el rubro, más compras junta.",
        "",
        "| Nivel del rubro | Combinaciones sobre el tope | De "
        "| Parte de lo comprado por Compra Ágil |",
        "|---|---|---|---|",
    ]
    for name in LEVELS:
        row = criterion[name]
        lines.append(
            f"| {LEVEL_NAMES[name]} | {number(row['over'])} | {number(row['groups'])} "
            f"| {_share(row['over_amount_utm'], row['amount_utm'])} |"
        )
    widest = criterion[LEVELS[0]]
    most = widest["over_amount_utm"] > widest["amount_utm"] / 2
    lines += [
        "",
        (
            "Leído así, la mayor parte de lo comprado por Compra Ágil"
            if most
            else "Leído así, una parte de lo comprado por Compra Ágil"
        )
        + " pasa el criterio de la directiva. Eso no es una lista de casos: incluye compras "
        "con licitación o convenio en "
        "curso, necesidades imprevisibles y gasto que la directiva no alcanzaba a ordenar "
        "en su primer año. Sirve para dimensionar, no para priorizar.",
        "",
        "## 4. Casos de la regla por sector",
        "",
        "| Sector | Casos | Priorizados | UTM de los casos "
        "| Comparten órdenes con la regla principal |",
        "|---|---|---|---|---|",
    ]
    sectors: dict[str, list[Row]] = {}
    for case in rule_cases:
        sectors.setdefault(case["buyer_sector"], []).append(case)
    ranked = sorted(sectors.items(), key=lambda item: -len(item[1]))
    for sector, group in ranked[:TOP_SECTORS]:
        lines.append(
            f"| {sector} | {number(len(group))} | "
            f"{number(sum(case['is_priority'] for case in group))} | "
            f"{number(sum(case['amount_utm'] for case in group))} | "
            f"{number(sum(case['in_main_rule'] for case in group))} |"
        )
    rest = ranked[TOP_SECTORS:]
    if rest:
        group = [case for _, cases_ in rest for case in cases_]
        lines.append(
            f"| Otros ({len(rest)} sectores) | {number(len(group))} | "
            f"{number(sum(case['is_priority'] for case in group))} | "
            f"{number(sum(case['amount_utm'] for case in group))} | "
            f"{number(sum(case['in_main_rule'] for case in group))} |"
        )

    in_main = sum(case["in_main_rule"] for case in priority)
    lines += [
        "",
        "## 5. Lista priorizada",
        "",
        f"Casos con el {share} % o más de sus órdenes en el {at_cap} % del tope o más, de mayor a "
        f"menor suma. Se muestran {min(TOP_CASES, len(priority))} de {number(len(priority))}. "
        f"{number(in_main)} de los {number(len(priority))} comparten alguna orden con un caso "
        "de la regla principal (mismo producto, 7 días); el resto son compras que esa regla "
        "no ve porque están separadas por semanas o meses.",
        "",
        "| Caso | Organismo | Unidad | Proveedor | Rubro | Órdenes | Meses | Fechas | UTM "
        "| En el tope |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for case in priority[:TOP_CASES]:
        lines.append(
            f"| {case['case_id']} | {case['buyer_org_name']} | {case['buyer_unit_name']} "
            f"| {case['supplier_name'] or case['supplier_code']} | {case['rubro_name']} "
            f"| {number(case['order_count'])} | {number(case['month_count'])} | {_dates(case)} "
            f"| {number(case['amount_utm'])} | {number(100 * case['at_cap_share'])} % |"
        )
    lines += [
        "",
        f"Las órdenes de cada caso están en `data/detection/{annual.CASE_ORDERS_NAME}`.",
        "",
        "## 6. Qué revisar en cada caso",
        "",
        "- Si la unidad tenía una licitación o un convenio del rubro en preparación o en "
        "curso, y las compras ágiles cubrían el período intermedio.",
        "- Si la necesidad se podía estimar a comienzos de año. Las compras por paciente, las "
        "emergencias y los reemplazos imprevistos no se planifican igual que un consumo "
        "mensual.",
        "- Si el producto tiene un solo proveedor posible (marcas exclusivas, repuestos "
        "originales). Licitar no cambiaría el proveedor, pero la vía sería trato directo "
        "fundado y no compras ágiles sucesivas.",
        "- Si las órdenes del caso siguen un calendario regular (una por mes, por el mismo "
        "monto) o responden a pedidos distintos.",
        "",
        "## 7. Límites",
        "",
        "- El año en curso está incompleto. Un caso con pocas órdenes hoy puede crecer, y "
        "algunas combinaciones bajo el tope lo pasarán antes de diciembre.",
        "- El rubro sale del catálogo de productos de cada línea, que llena el comprador. Un "
        "mismo bien puede estar catalogado en clases distintas, y una clase puede juntar "
        "bienes distintos.",
        f"- Exigir mismo proveedor y {rule.parametros.min_meses} meses deja fuera necesidades "
        "repartidas entre proveedores y compras concentradas en pocos meses.",
        "- Los productos de proveedor único quedan en la lista: son de los primeros en "
        "aparecer porque se compran todos los meses al mismo proveedor.",
        "- La directiva rige desde el 22-12-2025. Las compras anteriores no se evalúan con "
        "esta regla.",
        "- Los nombres aparecen como los publica ChileCompra.",
        "",
    ]
    return "\n".join(lines)


def write(settings: Settings, rules: list[AnnualRule], path: Path) -> Path:
    """The report for the version of the annual rule in force today (the latest)."""
    if not rules:
        raise ValueError("no annual rules to report on")
    rule = max(rules, key=lambda rule: rule.vigente_desde)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(settings, rule), encoding="utf-8")
    return path
