"""The strongest purchase-splitting cases, as one Markdown report.

The main list is the cases whose quotations show a purchase that was split when it was
published: two or more quotations asking for exactly the same, on the same day, each
with its budget at 90 % of the cap or more. A second, weaker reading is the "strong"
case: every quotation fetched, a single bidder in all and every budget at the cap.
Both are statistical indicators: the report says what to check in the documents, not
what happened.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import classification
from cl_procurement_integrity.detection.fragmentation import (
    CASE_ORDERS_NAME,
    CASES_NAME,
    FACT_NAME,
    NEAR_THRESHOLD,
    PRIORITY_IDENTICAL_ORDERS,
    SUPPLIER_PREFIX,
)
from cl_procurement_integrity.detection.rules import SIGNALS, Rule
from cl_procurement_integrity.dossiers import build as dossiers
from cl_procurement_integrity.dossiers.build import DISCLAIMER, number
from cl_procurement_integrity.graph.analytics import CASE_NEIGHBORHOODS_NAME
from cl_procurement_integrity.schemas.gold import FCT_QUOTATIONS_COLUMNS
from cl_procurement_integrity.sql import literal, parquet_or_empty

# Share of the cap from which a quotation budget counts as "set at the cap".
BUDGET_AT_CAP = NEAR_THRESHOLD
# Detailed cases per buyer organisation, so one hospital does not fill the section.
MAX_DETAILED_PER_ORG = 2
# Other quotations of the same organisation needed to say how usual a single bidder is.
MIN_REFERENCE_QUOTATIONS = 20
EXPLAINED = "explicación visible"
AGGRAVATED = "con agravantes"
UNEXPLAINED = "sin explicación visible"
READINGS = (AGGRAVATED, UNEXPLAINED, EXPLAINED)
# Characters of a quotation text quoted in the report.
MAX_QUOTE = 220
# Lines of a request that `request_summary` in gold carries.
REQUEST_LINES_SHOWN = 3
LINES_NAME = "order_lines.parquet"
# Priority cases below the score cut listed in the report.
BELOW_SHOWN = 15
ORDERS_NAME = "orders.parquet"
# Words in the order text that point to a purchase per patient, read after removing
# "ficha técnica" (a product data sheet); shared with the case classification.
PATIENT_PATTERN = classification.PATIENT_PATTERN
DATASHEET_PATTERN = classification.DATASHEET_PATTERN
# Share of a case's orders that must name patients for the case to count as explained.
PATIENT_SHARE = 0.5
# Days around a case in which a tender or framework order for the same product counts.
OTHER_PROCEDURE_DAYS = 365
# A sum over this many UTM needed the most demanding public tender.
LARGE_TENDER_UTM = 1000
# Rows of the tables about the earlier rule version.
EARLIER_ORGANISATIONS = 15
EARLIER_CASES = 20
# Compra Ágil orders the Observatorio catalogued as possible fragmentation.
LABELS_PATH = Path("docs/validacion/observatorio-fragmentacion.csv")

Row = dict[str, Any]

_CASES_SQL = """
with wanted as (
    select case_id, threshold_utm
    from cases
    where rule_version = $rule_version and score >= $min_score
),

orders as (
    select
        case_orders.case_id,
        quotations.quotation_code is not null as fetched,
        quotations.bidder_count,
        quotations.budget_utm,
        quotations.hours_open,
        quotations.mentions_cap
    from case_orders
    inner join wanted using (case_id)
    left join quotations using (quotation_code)
),

evidence as (
    select
        case_id,
        count(*) as orders,
        sum(fetched::int) as quotations,
        bool_and(bidder_count = 1) filter (where fetched) as single_bidder,
        min(budget_utm) filter (where fetched) as min_budget_utm,
        max(budget_utm) filter (where fetched) as max_budget_utm,
        median(hours_open) filter (where fetched) as median_hours_open,
        max(bidder_count) filter (where fetched) as max_bidders,
        coalesce(bool_or(mentions_cap), false) as mentions_cap
    from orders
    group by case_id
),

-- Quotations of a case that asked for exactly the same products and quantities, were
-- published on the same day and each had its budget at the cap. Requests for one
-- unit of each product are left out: they are price lists, not a quantity to buy.
requests as (
    select
        case_id,
        quotations.budget_utm,
        quotations.bidder_count,
        count(*) over (
            partition by case_id, quotations.published_at::date, quotations.request_key
        ) as identical
    from (select distinct case_id, quotation_code from case_orders) as case_quotations
    inner join wanted using (case_id)
    inner join quotations using (quotation_code)
    where quotations.request_key is not null
        and not quotations.unit_quantities_only
        and quotations.budget_utm >= $at_cap * wanted.threshold_utm
),

split as (
    select
        case_id,
        max(identical) as identical_requests,
        count(*) filter (identical >= 2) as split_quotations,
        sum(budget_utm) filter (identical >= 2) as split_budget_utm,
        max(bidder_count) filter (identical >= 2) as split_max_bidders
    from requests
    group by case_id
),

case_orgs as (
    select case_orders.case_id, any_value(fact.buyer_org_code) as buyer_org_code
    from case_orders
    inner join wanted using (case_id)
    inner join fact using (order_id)
    group by case_orders.case_id
),

-- Orders of the case whose text names patients, the usual reason to buy in parts.
texts as (
    select
        case_orders.case_id,
        avg(regexp_matches(
            regexp_replace(lower(coalesce(order_texts.order_description, '')), $datasheet, '', 'g'),
            $patients
        )::int) as patient_share
    from case_orders
    inner join wanted using (case_id)
    inner join order_texts using (order_id)
    group by case_orders.case_id
),

-- Orders of the same unit for the same product through a tender, a framework agreement
-- or a coordinated purchase, up to $other_days days before or after the case.
case_products as (
    select cases.case_id, cases.buyer_unit_code, cases.main_product_code,
        cases.first_sent_date, cases.last_sent_date
    from cases
    inner join wanted using (case_id)
),

other_orders as (
    select order_id, buyer_unit_code, sent_date
    from fact
    where (order_type in ('CM', 'CC') or (order_type = 'SE' and tender_code is not null))
        and buyer_unit_code in (select buyer_unit_code from case_products)
),

other_lines as (
    select distinct order_id, product_code
    from lines
    where product_code in (select main_product_code from case_products)
        and order_id in (select order_id from other_orders)
),

other_procedures as (
    select
        case_products.case_id,
        count(distinct other_orders.order_id)
            filter (other_orders.sent_date < case_products.first_sent_date) as other_before,
        count(distinct other_orders.order_id)
            filter (other_orders.sent_date > case_products.last_sent_date) as other_after
    from case_products
    inner join other_orders
        on case_products.buyer_unit_code = other_orders.buyer_unit_code
        and other_orders.sent_date
            between case_products.first_sent_date - to_days($other_days)
            and case_products.last_sent_date + to_days($other_days)
    inner join other_lines
        on other_orders.order_id = other_lines.order_id
        and case_products.main_product_code = other_lines.product_code
    group by case_products.case_id
),

-- How usual a single bidder is in the other fetched quotations of the organisation:
-- the quotations of the case itself are left out.
reference as (
    select
        case_orgs.case_id,
        count(*) as reference_quotations,
        avg((quotations.bidder_count = 1)::int) as reference_single_rate
    from case_orgs
    inner join fact using (buyer_org_code)
    inner join quotations using (order_id)
    left join case_orders as own
        on case_orgs.case_id = own.case_id and quotations.quotation_code = own.quotation_code
    where own.case_id is null
    group by case_orgs.case_id
)

select
    cases.case_id, cases.score, cases.threshold_utm, cases.order_count,
    cases.total_amount_utm, cases.total_amount_clp, cases.first_sent_date,
    cases.last_sent_date, cases.main_product_name,
    {signals},
    units.buyer_unit_name, units.buyer_org_name, units.buyer_sector, units.buyer_region,
    suppliers.supplier_name,
    evidence.quotations, evidence.single_bidder, evidence.min_budget_utm,
    evidence.max_budget_utm, evidence.median_hours_open, evidence.max_bidders,
    evidence.mentions_cap,
    evidence.quotations = evidence.orders as complete,
    evidence.min_budget_utm >= $at_cap * cases.threshold_utm as budget_at_cap,
    coalesce(split.identical_requests, 0) as identical_requests,
    coalesce(split.split_quotations, 0) as split_quotations,
    coalesce(split.split_budget_utm, 0) as split_budget_utm,
    split.split_max_bidders,
    coalesce(reference.reference_quotations, 0) as reference_quotations,
    reference.reference_single_rate,
    coalesce(texts.patient_share, 0) as patient_share,
    coalesce(other_procedures.other_before, 0) as other_before,
    coalesce(other_procedures.other_after, 0) as other_after,
    {pair_cases} as pair_cases
from cases
inner join evidence using (case_id)
left join split using (case_id)
left join reference using (case_id)
left join texts using (case_id)
left join other_procedures using (case_id)
left join units using (buyer_unit_code)
left join suppliers using (supplier_code)
{neighborhoods_join}
order by cases.score desc, cases.total_amount_utm desc, cases.case_id
"""


def scored_cases(settings: Settings, *, min_score: float, rule_version: int) -> list[Row]:
    """Every case of the rule version at or above `min_score`, with its quotation evidence."""
    gold, detection = settings.gold_dir, settings.detection_dir
    sources = {
        "cases": detection / CASES_NAME,
        "case_orders": detection / CASE_ORDERS_NAME,
        "quotations": gold / dossiers.QUOTATIONS_NAME,
        "fact": gold / FACT_NAME,
        "order_texts": settings.silver_dir / ORDERS_NAME,
        "lines": settings.silver_dir / LINES_NAME,
        "units": gold / "dim_buyer_units.parquet",
        "suppliers": gold / "dim_suppliers.parquet",
    }
    neighborhoods = settings.graph_dir / CASE_NEIGHBORHOODS_NAME
    has_graph = neighborhoods.exists()
    query = _CASES_SQL.format(
        signals=", ".join(f"cases.{name}" for name in SIGNALS),
        pair_cases="neighborhoods.pair_cases" if has_graph else "null",
        neighborhoods_join=(
            f"left join read_parquet({literal(neighborhoods)}) as neighborhoods using (case_id)"
            if has_graph
            else ""
        ),
    )
    con = duckdb.connect()
    try:
        for name, path in sources.items():
            if name == "quotations":
                parquet_or_empty(con, name, path, FCT_QUOTATIONS_COLUMNS)
            else:
                con.execute(f"create view {name} as select * from read_parquet({literal(path)})")
        cursor = con.execute(
            query,
            {
                "at_cap": BUDGET_AT_CAP,
                "rule_version": rule_version,
                "min_score": min_score,
                "patients": PATIENT_PATTERN,
                "datasheet": DATASHEET_PATTERN,
                "other_days": OTHER_PROCEDURE_DAYS,
            },
        )
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]
    finally:
        con.close()


def is_strong(case: Row) -> bool:
    return bool(case["complete"] and case["single_bidder"] and case["budget_at_cap"])


def is_split(case: Row) -> bool:
    """The case has identical requests published on the same day, each at the cap."""
    return bool(case["identical_requests"] >= 2)


def reading(case: Row) -> str:
    """How the order texts and the unit's other purchases bear on a case."""
    if case["patient_share"] >= PATIENT_SHARE:
        return EXPLAINED
    if aggravating(case):
        return AGGRAVATED
    return UNEXPLAINED


def aggravating(case: Row) -> list[str]:
    reasons = []
    if case["mentions_cap"]:
        reasons.append("texto que nombra el tope")
    if case["other_before"] or case["other_after"]:
        reasons.append("mismo producto por licitación o convenio")
    if case["total_amount_utm"] > LARGE_TENDER_UTM:
        reasons.append(f"suma sobre {number(LARGE_TENDER_UTM)} UTM")
    return reasons


def has_reference(case: Row) -> bool:
    return bool(case["reference_quotations"] >= MIN_REFERENCE_QUOTATIONS)


def _percent(share: float) -> str:
    return f"{number(100 * share)} %"


def _single_bidder_context(settings: Settings, complete: list[Row], strong: list[Row]) -> list[str]:
    """How usual a single bidder is, so the criterion is read against what is ordinary."""
    quotations = settings.gold_dir / dossiers.QUOTATIONS_NAME
    total, single = 0, 0
    if quotations.exists():
        row = duckdb.execute(
            "select count(*), count(*) filter (bidder_count = 1) "
            f"from read_parquet({literal(quotations)})"
        ).fetchone()
        assert row is not None
        total, single = row
    if not total:
        return [
            "### Qué tan común es un solo oferente",
            "",
            "Sin cotizaciones consultadas no hay con qué comparar: se bajan con "
            "`uv run cpi fetch-quotations`.",
            "",
        ]
    lines = [
        "### Qué tan común es un solo oferente",
        "",
        f"Un solo oferente no es raro: de las {number(total)} cotizaciones consultadas, "
        f"{number(single)} ({_percent(single / total)}) recibieron ofertas de un solo proveedor. "
        "Por eso, para cada caso se calcula qué parte de las otras cotizaciones consultadas "
        "del mismo organismo tuvo un solo oferente, dejando fuera las del propio caso.",
        "",
    ]
    compared = [case for case in complete if has_reference(case)]
    if compared:
        expected = sum(case["reference_single_rate"] ** case["quotations"] for case in compared)
        observed = sum(bool(case["single_bidder"]) for case in compared)
        lines += [
            f"En {number(len(compared))} casos con todas sus cotizaciones hay al menos "
            f"{MIN_REFERENCE_QUOTATIONS} cotizaciones del organismo para comparar. Si las "
            "cotizaciones de cada caso se parecieran a las demás de su organismo, se "
            f"esperarían unos {number(expected)} casos con un solo oferente en todas; hay "
            f"{number(observed)}. La diferencia existe, pero es una referencia gruesa: las "
            "cotizaciones de un caso comparten producto y proveedor, así que no son "
            "independientes entre sí.",
            "",
        ]
    bands = [
        (0.0, 0.3, "Menos del 30 %"),
        (0.3, 0.5, "Entre 30 % y 50 %"),
        (0.5, 1.01, "50 % o más"),
    ]
    lines += [
        "| Un solo oferente en las otras cotizaciones del organismo | Casos fuertes |",
        "|---|---|",
    ]
    for low, high, label in bands:
        count = sum(
            has_reference(case) and low <= case["reference_single_rate"] < high for case in strong
        )
        lines.append(f"| {label} | {count} |")
    lines += [
        "| Sin cotizaciones suficientes para comparar | "
        f"{sum(not has_reference(case) for case in strong)} |",
        "",
        "Donde un solo oferente es lo habitual, que el caso lo tenga en todas sus "
        "cotizaciones agrega poco: pesan más el presupuesto fijado en el tope y las órdenes "
        "repetidas. Donde es poco frecuente, es una señal más informativa. La referencia sale "
        "de cotizaciones de otros casos marcados, no de todas las compras del organismo.",
        "",
    ]
    return lines


def _readings_section(split: list[Row]) -> list[str]:
    """What strengthens or weakens the identical-request cases, from data already held."""

    def count(test: Any) -> str:
        return number(sum(bool(test(case)) for case in split))

    return [
        "### Qué refuerza o debilita cada caso",
        "",
        "Sin abrir documentos, dos fuentes ayudan a leer cada caso: el texto libre de sus "
        "órdenes y las demás compras de la misma unidad.",
        "",
        "| Señal | Efecto | Casos |",
        "|---|---|---|",
        f"| La mitad o más de las órdenes menciona pacientes o fichas | debilita "
        f"| {count(lambda case: case['patient_share'] >= PATIENT_SHARE)} |",
        f"| Alguna orden menciona pacientes o fichas | debilita "
        f"| {count(lambda case: case['patient_share'] > 0)} |",
        f"| El texto de alguna cotización nombra el tope de 100 UTM | refuerza "
        f"| {count(lambda case: case['mentions_cap'])} |",
        "| La unidad compró el mismo producto por licitación, convenio marco o compra "
        f"coordinada en los {OTHER_PROCEDURE_DAYS} días anteriores | refuerza "
        f"| {count(lambda case: case['other_before'])} |",
        f"| Lo mismo, en los {OTHER_PROCEDURE_DAYS} días posteriores | refuerza "
        f"| {count(lambda case: case['other_after'])} |",
        f"| Las órdenes del caso suman más de {number(LARGE_TENDER_UTM)} UTM | refuerza "
        f"| {count(lambda case: case['total_amount_utm'] > LARGE_TENDER_UTM)} |",
        "| La misma unidad y proveedor tienen tres casos o más (2020–2026) | contexto "
        f"| {count(lambda case: (case['pair_cases'] or 0) >= 3)} |",
        "",
        "Con eso cada caso recibe una lectura:",
        "",
        f"- **{EXPLAINED.capitalize()}**: la mitad o más de sus órdenes menciona pacientes "
        "o fichas. Comprar por paciente es una razón legítima para comprar en partes.",
        f"- **{AGGRAVATED.capitalize()}**: sin esa explicación, y además el texto nombra el "
        "tope, la unidad compra ese producto por otros procedimientos (así que la necesidad "
        f"era conocida y licitable), o la suma pasa de {number(LARGE_TENDER_UTM)} UTM.",
        f"- **{UNEXPLAINED.capitalize()}**: ninguna de las dos cosas.",
        "",
        "Ninguna lectura acredita ni descarta una infracción; ordena por dónde empezar la "
        "revisión documental. Que una orden no mencione pacientes no prueba que no lo fuera.",
        "",
    ]


def _reference(case: Row) -> str:
    if not has_reference(case):
        return "sin referencia"
    return f"{_percent(case['reference_single_rate'])} de {number(case['reference_quotations'])}"


def _dates(first: str, last: str) -> str:
    def chilean(day: str) -> str:
        year, month, date = day.split("-")
        return f"{date}-{month}-{year}"

    return chilean(first) if first == last else f"{chilean(first)} al {chilean(last)}"


def _pick_detailed(cases: list[Row], limit: int) -> list[Row]:
    ordered = sorted(
        cases,
        key=lambda case: (
            READINGS.index(reading(case)),
            -case["identical_requests"],
            -case["split_budget_utm"],
            case["case_id"],
        ),
    )
    per_org: Counter[str] = Counter()
    picked: list[Row] = []
    for case in ordered:
        if len(picked) == limit:
            break
        if per_org[case["buyer_org_name"]] < MAX_DETAILED_PER_ORG:
            per_org[case["buyer_org_name"]] += 1
            picked.append(case)
    return picked


def _identical_groups(dossier: Row) -> dict[tuple[str, str], list[Row]]:
    """Fetched quotations of the case by what they asked for and the day they were
    published, keeping the groups of two or more with every budget at the cap."""
    at_cap = BUDGET_AT_CAP * dossier["resumen"]["umbral_utm"]
    groups: dict[tuple[str, str], list[Row]] = {}
    seen: set[str] = set()
    for order in dossier["ordenes"]:
        detail = order["detalle_cotizacion"]
        if not detail or order["cotizacion"] in seen:
            continue
        seen.add(order["cotizacion"])
        eligible = (
            detail["clave_solicitud"]
            and not detail["solo_cantidades_unitarias"]
            and detail["presupuesto_utm"] >= at_cap
        )
        if eligible:
            key = (detail["clave_solicitud"], detail["publicada"][:10])
            groups.setdefault(key, []).append(detail)
    return {key: details for key, details in groups.items() if len(details) >= 2}


def _asked_for(group: list[Row]) -> str:
    summary = group[0]["solicitud"]
    if not summary:
        return ""
    more = " y más" if group[0]["productos_solicitados"] > REQUEST_LINES_SHOWN else ""
    return f" Cada una pidió: {summary}{more}."


def _budgets(details: list[Row]) -> str:
    budgets = [detail["presupuesto_utm"] for detail in details]
    if min(budgets) == max(budgets):
        return f"{number(budgets[0], 2)} UTM en todas"
    return f"entre {number(min(budgets), 2)} y {number(max(budgets), 2)} UTM"


def _observations(dossier: Row, case: Row) -> list[str]:
    """What the data shows about one case, each line a fact that can be checked."""
    orders = dossier["ordenes"]
    details = [order["detalle_cotizacion"] for order in orders if order["detalle_cotizacion"]]
    total, cap = len(orders), dossier["resumen"]["umbral_utm"]
    same_day = sum(order["mismo_dia_que_otra"] for order in orders)
    same_amount = sum(order["mismo_monto_que_otra"] for order in orders)
    near_cap = sum(order["cerca_del_tope"] for order in orders)
    lines = []
    for (_, day), group in sorted(_identical_groups(dossier).items(), key=lambda item: item[0][1]):
        times = sorted(detail["publicada"][11:] for detail in group)
        lines.append(
            f"{len(group)} cotizaciones pidieron exactamente lo mismo (mismos productos, "
            f"cantidades y unidades) y se publicaron el {_dates(day, day)}, entre las {times[0]} "
            f"y las {times[-1]}. Presupuesto de cada una: {_budgets(group)}." + _asked_for(group)
        )
    lines += [
        f"{same_day} de {total} órdenes se enviaron el mismo día que otra del caso.",
        f"{near_cap} de {total} órdenes están entre el 90 % y el 100 % del tope de "
        f"{number(cap)} UTM.",
    ]
    if same_amount:
        lines.append(f"{same_amount} de {total} órdenes tienen el mismo monto que otra del caso.")
    if len(details) < total:
        lines.append(f"Se consultó la cotización de {len(details)} de las {total} órdenes.")
    bidders = [detail["proveedores_que_cotizaron"] for detail in details]
    if max(bidders) == 1:
        lines.append(f"Las {len(details)} cotizaciones recibieron ofertas de un solo proveedor.")
    else:
        lines.append(
            f"En {sum(count > 1 for count in bidders)} de las {len(details)} cotizaciones "
            f"cotizó más de un proveedor (hasta {max(bidders)}); en todas se eligió al mismo."
        )
    hours = sorted(detail["horas_abierta"] for detail in details)
    lines += [
        f"Presupuesto publicado en las cotizaciones: {_budgets(details)}.",
        f"Estuvieron abiertas entre {number(hours[0], 1)} y {number(hours[-1], 1)} horas.",
    ]
    mentions = [detail["mencion_del_tope"] for detail in details if detail["mencion_del_tope"]]
    if mentions:
        lines.append(
            f"El texto de {len(mentions)} cotizaciones nombra el tope de 100 UTM: "
            f"«{mentions[0][:MAX_QUOTE]}»."
        )
    if case["other_before"] or case["other_after"]:
        lines.append(
            "La misma unidad compró el mismo producto por licitación, convenio marco o compra "
            f"coordinada en los {OTHER_PROCEDURE_DAYS} días anteriores ({case['other_before']} "
            f"órdenes) o posteriores ({case['other_after']} órdenes) al caso."
        )
    if case["patient_share"] > 0:
        lines.append(
            f"El texto de {_percent(case['patient_share'])} de las órdenes menciona pacientes "
            "o fichas: puede tratarse de compras por paciente."
        )
    graph = dossier["vecindario_grafo"]
    if graph and graph["casos_de_la_misma_unidad_y_proveedor"] > 1:
        lines.append(
            "La misma unidad y el mismo proveedor suman "
            f"{graph['casos_de_la_misma_unidad_y_proveedor']} casos con score alto "
            "(ambas versiones de la regla)."
        )
    if max(bidders) == 1 and has_reference(case):
        lines.append(
            f"En las otras {number(case['reference_quotations'])} cotizaciones consultadas del "
            f"mismo organismo, el {_percent(case['reference_single_rate'])} tuvo un solo oferente."
        )
    return lines


def _detail(dossier: Row, position: int, case: Row) -> list[str]:
    summary = dossier["resumen"]
    unit, supplier = summary["unidad_compra"], summary["proveedor"]
    letters = {
        key: chr(ord("A") + index)
        for index, key in enumerate(sorted(_identical_groups(dossier), key=lambda key: key[1]))
    }
    lines = [
        f"### 4.{position} {unit['organismo'].strip()} → {supplier['nombre'].strip()}",
        "",
        f"- **Caso**: `{dossier['caso']}`, score {number(dossier['score'], 2)}.",
        f"- **Lectura**: {reading(case)}"
        + (f" ({', '.join(aggravating(case))})." if reading(case) == AGGRAVATED else "."),
        f"- **Unidad de compra**: {unit['nombre']} (código {unit['codigo']}), {unit['region']}.",
        f"- **Proveedor**: {supplier['nombre'].strip()}, RUT {supplier['rut']}.",
        f"- **Producto principal**: {summary['producto_principal']['nombre']}.",
        f"- **Órdenes**: {summary['ordenes']}, enviadas: "
        f"{_dates(summary['primera_orden'], summary['ultima_orden'])}.",
        f"- **Suma**: ${number(summary['monto_total_clp'])} "
        f"({number(summary['monto_total_utm'], 1)} UTM), "
        f"{number(summary['monto_total_utm'] / summary['umbral_utm'], 1)} veces el tope.",
        "",
        "Qué muestran los datos:",
        "",
        *[f"- {line}" for line in _observations(dossier, case)],
        "",
        "La columna Solicitud marca con la misma letra las cotizaciones que pidieron "
        "exactamente lo mismo el mismo día.",
        "",
        "| Orden | Enviada | Monto | UTM | Cotización | Publicada | Solicitud "
        "| Presupuesto (UTM) | Ofertas |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for order in dossier["ordenes"]:
        detail = order["detalle_cotizacion"]
        prefix = (
            f"| [{order['codigo']}]({order['enlace']}) "
            f"| {_dates(order['fecha_envio'], order['fecha_envio'])} "
            f"| ${number(order['monto_clp'])} | {number(order['monto_utm'], 2)} "
            f"| {order['cotizacion'] or 'no informada'} "
        )
        if detail is None:
            lines.append(prefix + "| sin consultar | | | |")
            continue
        letter = letters.get((detail["clave_solicitud"], detail["publicada"][:10]), "")
        if letter and detail["presupuesto_utm"] < BUDGET_AT_CAP * summary["umbral_utm"]:
            letter = ""
        day, time = detail["publicada"][:10], detail["publicada"][11:]
        lines.append(
            prefix + f"| {_dates(day, day)} {time} | {letter} "
            f"| {number(detail['presupuesto_utm'], 2)} | {detail['proveedores_que_cotizaron']} |"
        )
    return [*lines, ""]


def _separation(values: list[float], flags: list[bool]) -> float | None:
    """Chance that a case with the pattern has a higher value than one without it
    (0,5 means the value does not tell them apart)."""
    with_pattern = [value for value, flag in zip(values, flags, strict=True) if flag]
    without = [value for value, flag in zip(values, flags, strict=True) if not flag]
    if not with_pattern or not without:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in with_pattern for b in without)
    return wins / (len(with_pattern) * len(without))


def _score_check(fetched: list[Row], rule: Rule, min_score: float, below: list[Row]) -> list[str]:
    """How the score and its signals relate to the identical-request pattern."""
    flags = [is_split(case) for case in fetched]
    lines = [
        "## 8. Qué dice esto del score",
        "",
        "El score ordena los casos con cinco señales que salen solo de las órdenes. Las "
        "cotizaciones permiten contrastarlo: si funciona, los casos con solicitudes idénticas "
        "el mismo día deberían tener valores más altos. La última columna es la probabilidad "
        "de que un caso con el patrón tenga un valor mayor que uno sin él; 0,50 significa que "
        "la señal no los distingue.",
        "",
        "| Señal | Peso | Promedio con el patrón | Promedio sin el patrón | Separación |",
        "|---|---|---|---|---|",
    ]
    for name, weight in [*((name, rule.senales[name].peso) for name in SIGNALS), ("score", None)]:
        values = [float(case[name]) for case in fetched]
        with_pattern = [value for value, flag in zip(values, flags, strict=True) if flag]
        without = [value for value, flag in zip(values, flags, strict=True) if not flag]
        separation = _separation(values, flags)
        lines.append(
            f"| `{name}` | {'' if weight is None else number(weight, 2)} "
            f"| {number(sum(with_pattern) / len(with_pattern), 2) if with_pattern else ''} "
            f"| {number(sum(without) / len(without), 2) if without else ''} "
            f"| {'' if separation is None else number(separation, 2)} |"
        )
    lines += [
        "",
        "| Score | Casos con cotizaciones | Con solicitudes idénticas |",
        "|---|---|---|",
    ]
    edges = [edge / 10 for edge in range(round(min_score * 10), 10)]
    for low in edges:
        band = [
            case
            for case in fetched
            if low <= case["score"] < low + 0.1 or (low == edges[-1] and case["score"] >= low)
        ]
        if band:
            split = sum(is_split(case) for case in band)
            lines.append(
                f"| {number(low, 1)} a {number(low + 0.1, 1)} | {number(len(band))} "
                f"| {number(split)} ({_percent(split / len(band))}) |"
            )
    lines += [
        "",
        "La comparación solo cubre casos sobre el score mínimo, porque son los únicos con "
        "cotizaciones consultadas.",
        "",
        "### Prioridad sin score",
        "",
        "La revisión manual de 50 casos contra sus documentos (`docs/validacion/"
        "resultado-revision.md`) llegó a lo mismo por otro camino: más de la mitad de los "
        "casos de score bajo resultó fragmentación probable, y entre los de score alto hubo "
        "varios explicados. Las órdenes idénticas enviadas el mismo día, cada una en el tope, "
        "marcaron menos casos, pero casi todos resultaron probables. Por eso la prioridad "
        "ya no depende del score: es prioritario todo caso con al menos "
        f"{PRIORITY_IDENTICAL_ORDERS} órdenes así (columna `is_priority` de la detección), "
        "que se calcula con la descarga masiva y no necesita cotizaciones. El score queda "
        "solo para desempatar y sus pesos siguen sin calibrar. Criterios y fuentes en "
        "`docs/validacion/priorizacion.md`.",
        "",
    ]
    if below:
        lines += [
            f"Casos prioritarios con score bajo {number(min_score, 1)}, que el corte por score "
            f"dejaba fuera ({number(len(below))}; se muestran los "
            f"{number(min(len(below), BELOW_SHOWN))} con más órdenes idénticas):",
            "",
            _CASE_COLUMNS + " | Órdenes idénticas |",
            "|---|---|---|---|---|---|---|---|---|",
            *[_case_row(case, str(case["identical_orders"])) for case in below[:BELOW_SHOWN]],
            "",
        ]
    return lines


def _case_row(case: Row, *extra: str) -> str:
    cells = [
        f"`{case['case_id']}`",
        number(case["score"], 2),
        str(case["order_count"]),
        number(case["total_amount_utm"]),
        _dates(case["first_sent_date"].isoformat(), case["last_sent_date"].isoformat()),
        case["buyer_org_name"].strip(),
        case["supplier_name"].strip(),
        case["main_product_name"],
        *extra,
    ]
    return "| " + " | ".join(cells) + " |"


_CASE_COLUMNS = (
    "| Caso | Score | Órdenes | Suma (UTM) | Fechas | Organismo | Proveedor | Producto principal"
)


_IDENTICAL_ORDERS_SQL = """
-- Detection already counts, per case, the identical orders at the cap sent on one day.
with found as (
    select
        case_id,
        count(*) filter (near_threshold and identical_same_day >= $priority_identical)
            as orders_involved,
        sum(total_amount_utm) filter (near_threshold and identical_same_day >= $priority_identical)
            as utm_involved
    from case_orders
    group by case_id
)

select
    cases.case_id, cases.score, cases.order_count, cases.total_amount_utm,
    cases.first_sent_date, cases.last_sent_date, cases.main_product_name,
    units.buyer_org_name, suppliers.supplier_name,
    cases.identical_orders, found.orders_involved, found.utm_involved
from cases
inner join found using (case_id)
left join units using (buyer_unit_code)
left join suppliers using (supplier_code)
where cases.rule_version = $rule_version and cases.is_priority
order by cases.identical_orders desc, found.utm_involved desc, cases.case_id
"""


def identical_orders(settings: Settings, *, rule_version: int) -> tuple[list[Row], dict[int, int]]:
    """Priority cases of a rule version (identical orders sent on the same day, each at
    the cap) and how many cases the version has per year. Needs no quotation data."""
    gold, detection = settings.gold_dir, settings.detection_dir
    sources = {
        "cases": detection / CASES_NAME,
        "case_orders": detection / CASE_ORDERS_NAME,
        "units": gold / "dim_buyer_units.parquet",
        "suppliers": gold / "dim_suppliers.parquet",
    }
    con = duckdb.connect()
    try:
        for name, path in sources.items():
            con.execute(f"create view {name} as select * from read_parquet({literal(path)})")
        cursor = con.execute(
            _IDENTICAL_ORDERS_SQL,
            {"priority_identical": PRIORITY_IDENTICAL_ORDERS, "rule_version": rule_version},
        )
        columns = [column[0] for column in cursor.description]
        found = [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]
        per_year = con.execute(
            "select year(first_sent_date), count(*) from cases where rule_version = ? "
            "group by 1 order by 1",
            [rule_version],
        ).fetchall()
    finally:
        con.close()
    return found, {int(year): int(count) for year, count in per_year}


def _earlier_period(
    settings: Settings, rules: list[Rule], rule: Rule, fetched: list[Row]
) -> list[str]:
    """The same question for the rule version before `rule`, answered from orders alone."""
    earlier = next((r for r in rules if r.id == rule.id and r.version == rule.version - 1), None)
    if earlier is None or not (settings.silver_dir / LINES_NAME).exists():
        return []
    found, per_year = identical_orders(settings, rule_version=earlier.version)
    cap, at_cap = earlier.umbral_utm, BUDGET_AT_CAP * earlier.umbral_utm
    end = earlier.vigente_hasta.strftime("%d-%m-%Y") if earlier.vigente_hasta else "hoy"
    lines = [
        f"## 9. Antes del cambio de norma: el tope de {number(cap)} UTM",
        "",
        f"Hasta el {end} el tope de la Compra Ágil era de {number(cap)} UTM "
        f"({'; '.join(earlier.norma)}). De ese período la API no entrega cotizaciones, así "
        "que no se puede ver qué se pidió ni cuántos cotizaron. Sí se puede hacer la pregunta "
        "equivalente con las órdenes, que traen sus líneas: cuántos casos tienen órdenes "
        "idénticas (mismos productos, cantidades y montos por línea) enviadas el mismo día, "
        f"cada una de {number(at_cap)} UTM o más.",
        "",
        f"La regla de ese período marca {number(sum(per_year.values()))} casos. En "
        f"**{number(len(found))}** hay órdenes idénticas el mismo día: "
        f"{number(sum(case['orders_involved'] for case in found))} órdenes por "
        f"{number(sum(case['utm_involved'] for case in found))} UTM. En "
        f"{number(sum(case['identical_orders'] >= 3 for case in found))} casos son tres o "
        "más. Es un patrón compatible con fragmentación, no una infracción acreditada: "
        "determinarla exige el expediente de cada compra.",
        "",
    ]
    current, _ = identical_orders(settings, rule_version=rule.version)
    with_orders = {case["case_id"] for case in current}
    both = [case for case in fetched if case["case_id"] in with_orders]
    if both:
        confirmed = sum(is_split(case) for case in both)
        split = sum(is_split(case) for case in fetched)
        lines += [
            "Qué tan bien reemplaza este criterio a las cotizaciones se puede medir en el "
            f"período actual, donde existen ambos: de los {number(len(both))} casos con "
            "órdenes idénticas y cotizaciones consultadas, "
            f"{number(confirmed)} ({_percent(confirmed / len(both))}) tienen también "
            "solicitudes idénticas el mismo día"
            + (
                f", y el criterio encuentra {_percent(confirmed / split)} de los casos con "
                "ese patrón."
                if split
                else "."
            ),
            "",
        ]
    by_year: Counter[int] = Counter(case["first_sent_date"].year for case in found)
    many: Counter[int] = Counter(
        case["first_sent_date"].year for case in found if case["identical_orders"] >= 3
    )
    lines += [
        "| Año | Casos de la regla | Con órdenes idénticas el mismo día | Con tres o más |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {year} | {number(total)} | {number(by_year[year])} "
        f"({_percent(by_year[year] / total)}) | {number(many[year])} |"
        for year, total in per_year.items()
    ]
    by_org: dict[str, list[Row]] = {}
    for case in found:
        by_org.setdefault((case["buyer_org_name"] or "Sin nombre").strip(), []).append(case)
    lines += [
        "",
        f"Los {EARLIER_ORGANISATIONS} organismos con más casos, de {number(len(by_org))}:",
        "",
        "| Organismo | Casos | Órdenes idénticas | Suma (UTM) |",
        "|---|---|---|---|",
    ]
    ranked = sorted(by_org.items(), key=lambda item: (-len(item[1]), item[0]))
    for org, items in ranked[:EARLIER_ORGANISATIONS]:
        lines.append(
            f"| {org} | {number(len(items))} "
            f"| {number(sum(case['orders_involved'] for case in items))} "
            f"| {number(sum(case['utm_involved'] for case in items))} |"
        )
    lines += [
        "",
        f"Los {EARLIER_CASES} casos con más órdenes idénticas en un mismo día:",
        "",
        _CASE_COLUMNS + " | Idénticas |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [_case_row(case, str(case["identical_orders"])) for case in found[:EARLIER_CASES]]
    lines += [
        "",
        "Además de los límites generales, aquí pesan dos: órdenes idénticas pueden ser "
        "compras por paciente o entregas programadas, y sin cotizaciones no se sabe si "
        "se pidieron juntas o por separado.",
        "",
    ]
    return lines


def _labelled_coverage(settings: Settings, labels: Path) -> list[Row]:
    """Orders the Observatorio catalogued as possible fragmentation, per report, and how
    many of them each rule puts in a case."""
    detection = settings.detection_dir
    sources = {
        "fact": settings.gold_dir / FACT_NAME,
        "main_orders": detection / CASE_ORDERS_NAME,
        "supplier_orders": detection / f"{SUPPLIER_PREFIX}_case_orders.parquet",
    }
    con = duckdb.connect()
    try:
        for name, path in sources.items():
            con.execute(f"create view {name} as select * from read_parquet({literal(path)})")
        cursor = con.execute(
            f"""
            with labels as (
                select * from read_csv({literal(labels)}, all_varchar = true)
            ),

            labelled as (
                select distinct labels.informe, labels.organismo, fact.order_id
                from labels
                inner join fact
                    on (labels.tipo_codigo = 'orden' and fact.order_code = labels.codigo)
                    or (labels.tipo_codigo = 'cotizacion' and fact.quotation_code = labels.codigo)
            )

            select
                informe,
                any_value(organismo) as organismo,
                count(*) as orders,
                count(*) filter (order_id in (select order_id from main_orders)) as main_rule,
                count(*) filter (order_id in (select order_id from supplier_orders))
                    as supplier_rule
            from labelled
            group by informe
            order by informe
            """
        )
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]
    finally:
        con.close()


def _supplier_rule(settings: Settings, rules: list[Rule], number_: int) -> list[str]:
    """The wider rule: same unit and supplier, any product."""
    cases_path = settings.detection_dir / f"{SUPPLIER_PREFIX}_cases.parquet"
    if not cases_path.exists():
        return []
    con = duckdb.connect()
    try:
        per_version = con.execute(
            f"""
            select
                rule_version, any_value(threshold_utm), count(*),
                count(*) filter (first_sent_date = last_sent_date),
                count(*) filter (total_amount_utm >= 2 * threshold_utm),
                count(*) filter (score >= 0.6),
                min(first_sent_date), max(last_sent_date)
            from read_parquet({literal(cases_path)})
            group by rule_version
            order by rule_version
            """
        ).fetchall()
        organisations = con.execute(
            f"""
            select trim(units.buyer_org_name), count(*), sum(cases.order_count),
                sum(cases.total_amount_utm)
            from read_parquet({literal(cases_path)}) as cases
            left join read_parquet({literal(settings.gold_dir / "dim_buyer_units.parquet")})
                as units using (buyer_unit_code)
            where cases.rule_version = (select max(rule_version)
                                        from read_parquet({literal(cases_path)}))
            group by 1
            order by 2 desc, 1
            limit {EARLIER_ORGANISATIONS}
            """
        ).fetchall()
    finally:
        con.close()
    lines = [
        f"## {number_}. Regla ampliada: mismo proveedor, cualquier producto",
        "",
        "La regla principal exige el mismo producto principal. El Observatorio de "
        "ChileCompra, en cambio, cataloga como posible fragmentación compras al mismo "
        "proveedor de productos distintos el mismo día o en días cercanos (sábanas y jabón, "
        "álbumes y láminas de dibujo), y la Directiva 35/2025 habla de requerimientos de un "
        "mismo rubro. La regla `fragmentacion_compra_agil_proveedor` "
        "(`rules/proveedor/`) junta las órdenes de Compra Ágil de una unidad a un mismo "
        "proveedor, de cualquier producto, a 7 días o menos una de otra, ninguna sobre el "
        "tope y cuya suma lo supera. Es más amplia y tiene más falsos positivos: comprar "
        "varias cosas a un mismo proveedor en una semana es frecuente y legítimo.",
        "",
        "| Tope | Período | Casos | Todas las órdenes el mismo día | Suma de dos topes o más "
        "| Score de 0,6 o más |",
        "|---|---|---|---|---|---|",
    ]
    for _, cap, total, same_day, double, high, first, last in per_version:
        lines.append(
            f"| {number(cap)} UTM | {_dates(first.isoformat(), last.isoformat())} "
            f"| {number(total)} | {number(same_day)} | {number(double)} | {number(high)} |"
        )
    if LABELS_PATH.exists():
        coverage = _labelled_coverage(settings, LABELS_PATH)
        lines += [
            "",
            "Contraste con las compras ágiles que el Observatorio catalogó como posible "
            f"fragmentación (`{LABELS_PATH}`, ver `docs/informes/validacion-externa.md`): "
            "cuántas de esas órdenes quedan en algún caso de cada regla, sin importar el score.",
            "",
            "| Informe | Organismo | Órdenes en los datos | Regla principal | Regla ampliada |",
            "|---|---|---|---|---|",
        ]
        lines += [
            f"| {row['informe']} | {row['organismo']} | {number(row['orders'])} "
            f"| {number(row['main_rule'])} | {number(row['supplier_rule'])} |"
            for row in coverage
        ]
        lines += [
            f"| **Total** | | {number(sum(row['orders'] for row in coverage))} "
            f"| {number(sum(row['main_rule'] for row in coverage))} "
            f"| {number(sum(row['supplier_rule'] for row in coverage))} |",
            "",
            "Lo que queda fuera de la regla ampliada son compras separadas por más de 7 días "
            "o compras ágiles junto a otro procedimiento, que ninguna de las dos reglas mira.",
        ]
    lines += [
        "",
        "Organismos con más casos de la regla ampliada en el período del tope vigente:",
        "",
        "| Organismo | Casos | Órdenes | Suma (UTM) |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {org or 'Sin nombre'} | {number(cases)} | {number(orders)} | {number(total)} |"
        for org, cases, orders, total in organisations
    ]
    lines += [
        "",
        "Esta regla sirve para cobertura, no para priorizar: el score se calcula con las "
        "mismas señales de la regla principal, que no fueron pensadas para compras de "
        "productos distintos, y deja bajo 0,6 a casi todos los casos que el Observatorio "
        "catalogó. Sus casos no tienen expediente ni cotizaciones consultadas todavía.",
        "",
    ]
    return lines


def render(
    settings: Settings,
    rules: list[Rule],
    *,
    min_score: float = 0.6,
    rule_version: int = 2,
    detailed: int = 12,
) -> str:
    """The report as Markdown."""
    cases = scored_cases(settings, min_score=min_score, rule_version=rule_version)
    priority, _ = identical_orders(settings, rule_version=rule_version)
    below = [case for case in priority if case["score"] < min_score]
    fetched = [case for case in cases if case["quotations"]]
    split = [case for case in fetched if is_split(case)]
    complete = [case for case in cases if case["complete"]]
    strong = [case for case in complete if is_strong(case)]
    cap = cases[0]["threshold_utm"] if cases else 0
    at_cap_text = f"{number(BUDGET_AT_CAP * cap)} UTM"
    contested = [case for case in split if case["split_max_bidders"] > 1]
    levels = classification.counts(settings).get(rule_version, {})

    lines = [
        "# Casos de fragmentación en Compra Ágil: los patrones más fuertes",
        "",
        f"Regla `fragmentacion_compra_agil` versión {rule_version} (tope de {number(cap)} UTM). "
        "Fuente de los datos: Dirección ChileCompra.",
        "",
        f"> {DISCLAIMER}",
        "",
        "Se reproduce con `uv run cpi report-cases`. El expediente completo de cualquier caso "
        "se genera con `uv run cpi dossier --case <ID>`.",
        "",
        "## 1. Resumen",
        "",
        "El patrón más claro que muestran los datos es la compra que nace dividida: la unidad "
        "publica el mismo día varias cotizaciones que piden exactamente lo mismo, cada una con "
        "presupuesto a la medida del tope, y todas terminan en órdenes al mismo proveedor. "
        "Ninguno de estos casos está confirmado: lo que sigue ordena qué revisar primero en "
        "los documentos.",
        "",
        "| Paso | Casos |",
        "|---|---|",
        f"| Score de {number(min_score, 1)} o más | {number(len(cases))} |",
        "| Prioritarios: órdenes idénticas enviadas el mismo día, cada una en el tope, "
        f"con cualquier score | {number(len(priority))} |",
        f"| De ellos, con score bajo {number(min_score, 1)} (sección 8) | {number(len(below))} |",
        f"| Con al menos una cotización consultada | {number(len(fetched))} |",
        "| **Con solicitudes idénticas publicadas el mismo día, cada una en el tope** "
        f"| **{number(len(split))}** |",
        f"| De ellos, con más de un oferente en alguna de esas cotizaciones "
        f"| {number(len(contested))} |",
        "| De ellos, con tres o más solicitudes idénticas el mismo día "
        f"| {number(sum(case['identical_requests'] >= 3 for case in split))} |",
        "| De ellos, con texto que nombra el tope de 100 UTM "
        f"| {number(sum(bool(case['mentions_cap']) for case in split))} |",
        "",
        f"Esos {number(len(split))} casos reúnen "
        f"{number(sum(case['split_quotations'] for case in split))} cotizaciones idénticas a "
        "otra del mismo día, con presupuestos que suman "
        f"{number(sum(case['split_budget_utm'] for case in split))} UTM. "
        "Contando todas sus órdenes, suman "
        f"{number(sum(case['order_count'] for case in split))} órdenes por "
        f"${number(sum(float(case['total_amount_clp']) for case in split) / 1e6)} millones "
        f"({number(sum(case['total_amount_utm'] for case in split))} UTM).",
        "",
        "Clasificación automática de todos los casos de la regla "
        "(`fragmentation_case_classes.parquet`, `uv run cpi classify`; contraste con la "
        "revisión manual en `docs/validacion/priorizacion.md`):",
        "",
        "| Nivel | Casos |",
        "|---|---|",
        *[
            f"| {classification.LEVEL_LABELS[level]} | {number(levels.get(level, 0))} |"
            for level in classification.LEVELS
        ],
        "",
        "Cómo se leen esos casos con el texto de sus órdenes y las demás compras de la unidad "
        "(sección 2):",
        "",
        "| Lectura | Casos |",
        "|---|---|",
        *[
            f"| {label.capitalize()} | {number(sum(reading(case) == label for case in split))} |"
            for label in READINGS
        ],
        "",
        "Una segunda lectura, más débil, mira cuántos proveedores cotizaron:",
        "",
        "| Paso | Casos |",
        "|---|---|",
        f"| Con la cotización de todas sus órdenes consultada | {number(len(complete))} |",
        "| De ellos, un solo proveedor cotizó en todas | "
        f"{number(sum(bool(case['single_bidder']) for case in complete))} |",
        f"| De ellos, todos los presupuestos en {at_cap_text} o más | "
        f"{number(sum(bool(case['budget_at_cap']) for case in complete))} |",
        f"| Ambas cosas (un solo oferente y presupuesto en el tope) | {number(len(strong))} |",
        "| De ellos, además con solicitudes idénticas el mismo día | "
        f"{number(sum(is_split(case) for case in strong))} |",
        "",
        "## 2. Qué se busca",
        "",
        "La regla marca series de órdenes de la misma unidad de compra, al mismo proveedor y "
        "por el mismo producto principal, a 7 días o menos una de otra, ninguna sobre el tope "
        "y cuya suma lo supera. Eso solo dice que la compra se hizo en partes.",
        "",
        "### Solicitudes idénticas el mismo día",
        "",
        "Un caso entra en la lista principal cuando, entre las cotizaciones de sus órdenes, "
        "hay dos o más que:",
        "",
        "- piden los mismos productos, en las mismas cantidades y unidades;",
        "- se publicaron el mismo día;",
        f"- tienen cada una un presupuesto de {at_cap_text} o más.",
        "",
        "Es decir, al momento de publicar, la unidad ya conocía la necesidad completa y la "
        "pidió en partes del tamaño del tope. Que haya habido uno o varios oferentes no "
        "cambia esa lectura: la norma prohíbe dividir la compra para eludir el procedimiento "
        "que corresponde, no depende de cuántos cotizaron. Cuando hubo varios oferentes, "
        "además, la explicación de proveedor único no aplica.",
        "",
        'ChileCompra lo dice en términos más amplios: "si la suma de los requerimientos '
        "anuales de un mismo rubro supera las 100 UTM, corresponde realizar una licitación "
        'pública y no múltiples compras ágiles" (Directiva N° 35/2025). Contraste con el '
        "Observatorio y la Contraloría: `docs/informes/validacion-externa.md`.",
        "",
        "Quedan fuera las cotizaciones que piden una unidad de cada producto: funcionan como "
        "lista de precios y dos iguales pueden corresponder a compras distintas.",
        "",
        "Lo que la lista no puede descartar son las explicaciones legítimas: compra por "
        "paciente o por pabellón, programación por etapas, entregas parciales o una "
        "contingencia. Tampoco dice qué procedimiento correspondía: eso depende del monto "
        "total y de si existía convenio marco o contrato vigente.",
        "",
        *_readings_section(split),
        *_single_bidder_context(settings, complete, strong),
        "## 3. Dónde se concentran",
        "",
        "| Organismo | Casos con solicitudes idénticas | Cotizaciones idénticas "
        "| Presupuestos (UTM) | Casos de un solo oferente en el tope |",
        "|---|---|---|---|---|",
    ]
    by_org: dict[str, list[Row]] = {}
    for case in {case["case_id"]: case for case in [*split, *strong]}.values():
        by_org.setdefault(case["buyer_org_name"].strip(), []).append(case)

    def org_order(item: tuple[str, list[Row]]) -> tuple[int, int, str]:
        return (-sum(is_split(case) for case in item[1]), -len(item[1]), item[0])

    for org, items in sorted(by_org.items(), key=org_order):
        lines.append(
            f"| {org} | {sum(is_split(case) for case in items)} "
            f"| {sum(case['split_quotations'] for case in items)} "
            f"| {number(sum(case['split_budget_utm'] for case in items))} "
            f"| {sum(is_strong(case) for case in items)} |"
        )

    picked = _pick_detailed(split, detailed)
    lines += [
        "",
        "## 4. Casos en detalle",
        "",
        f"{len(picked)} casos, primero los {AGGRAVATED} y dentro de cada lectura los de más "
        "solicitudes idénticas el mismo día, con un máximo de "
        f"{MAX_DETAILED_PER_ORG} por organismo. Los enlaces llevan a la orden en Mercado Público.",
        "",
    ]
    for position, case in enumerate(picked, start=1):
        dossier = dossiers.build(settings, rules, case["case_id"])
        assert dossier is not None
        lines += _detail(dossier, position, case)

    lines += [
        "## 5. Qué revisar en cada caso",
        "",
        "Ninguna de estas preguntas se responde con los datos publicados; todas requieren "
        "el expediente de la compra:",
        "",
    ]
    rule = next(rule for rule in rules if rule.version == rule_version)
    lines += [f"- {item.descripcion}" for item in rule.atenuantes]
    lines += [
        "- Si el requerimiento se conocía completo antes de la primera cotización.",
        "- Si el fundamento de cada orden explica por qué no se agregó la compra.",
        "- Si cada cotización idéntica corresponde a un destino distinto (paciente, servicio, "
        "entrega) que justifique tramitarla por separado.",
        "",
        "## 6. Casos con solicitudes idénticas el mismo día",
        "",
        "Idénticas es el mayor número de cotizaciones iguales publicadas un mismo día; "
        "Oferentes, el máximo de proveedores que cotizó en una de ellas; Lectura, la de la "
        "sección 2.",
        "",
        _CASE_COLUMNS + " | Idénticas | Oferentes | Lectura |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for case in sorted(
        split,
        key=lambda case: (
            READINGS.index(reading(case)),
            -case["identical_requests"],
            -case["score"],
        ),
    ):
        lines.append(
            _case_row(
                case,
                str(case["identical_requests"]),
                str(case["split_max_bidders"]),
                reading(case),
            )
        )

    only_strong = [case for case in strong if not is_split(case)]
    lines += [
        "",
        "## 7. Casos de un solo oferente con presupuesto en el tope",
        "",
        f"Los {number(len(only_strong))} casos que cumplen la segunda lectura y no están en la "
        "lista anterior: todas sus cotizaciones se consultaron, en todas cotizó un solo "
        "proveedor y cada presupuesto fue de "
        f"{at_cap_text} o más. La última columna es la parte de las otras cotizaciones "
        "consultadas del organismo que tuvo un solo oferente, y sobre cuántas se calculó.",
        "",
        _CASE_COLUMNS + " | Un oferente en el organismo |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    lines += [_case_row(case, _reference(case)) for case in only_strong]

    lines += ["", *_score_check(fetched, rule, min_score, below)]
    earlier = _earlier_period(settings, rules, rule, fetched)
    lines += earlier
    section = 10 if earlier else 9
    wider = _supplier_rule(settings, rules, section)
    lines += wider
    lines += [
        f"## {section + 1 if wider else section}. Límites",
        "",
        f"- De los {number(len(cases))} casos con score alto, "
        f"{number(len(cases) - len(fetched))} no tienen ninguna cotización consultada y "
        f"{number(len(fetched) - len(complete))} tienen solo parte: la orden no nombra su "
        "cotización, o es de 2024 y la API no la tiene. No por eso son más débiles.",
        "- Dos cotizaciones cuentan como idénticas solo si coinciden productos, cantidades y "
        "unidades. Una compra dividida en partes desiguales no se detecta así.",
        "- Los códigos de producto los elige quien publica y a veces no describen lo pedido; "
        "la coincidencia es de lo que se registró, no de lo que se entregó.",
        "- Solo se revisan casos con un mismo proveedor y un mismo producto principal.",
        "- Los pesos del score no están calibrados contra casos confirmados; solo desempatan.",
        "- La prioridad se validó con 50 casos revisados por una sola persona, que además "
        "construyó las reglas: la precisión de cada lista tiene intervalos amplios.",
        "- Los nombres aparecen como los publica ChileCompra.",
        "",
    ]
    return "\n".join(lines)


def write(settings: Settings, rules: list[Rule], path: Path, **options: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(settings, rules, **options), encoding="utf-8")
    return path
