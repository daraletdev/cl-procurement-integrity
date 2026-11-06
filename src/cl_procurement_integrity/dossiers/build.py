"""Case dossiers: everything needed to review one detected case, as JSON and as a page.

A dossier names the orders with their public links, the rule version and legal basis
that produced the case, each signal with its weight, the mitigating circumstances
still to be checked, and the bronze files the data came from.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import CASE_ORDERS_NAME, CASES_NAME
from cl_procurement_integrity.detection.rules import SIGNALS, Rule
from cl_procurement_integrity.graph.analytics import CASE_NEIGHBORHOODS_NAME
from cl_procurement_integrity.ingest import bulk
from cl_procurement_integrity.sql import literal

DISCLAIMER = (
    "Los resultados son indicios estadísticos basados en patrones objetivos de datos "
    "públicos. No constituyen prueba de fraude, colusión ni una determinación legal. "
    "Cada caso requiere verificación documental independiente. Fuente de los datos: "
    "Dirección ChileCompra."
)
PENDING = "pendiente de verificación documental"
QUOTATIONS_NAME = "fct_quotations.parquet"
GRAPH_SCOPE = (
    "El grafo contiene solo los casos de mayor score y las cotizaciones consultadas "
    "para ellos. Coincidir en cotizaciones con otros proveedores es lo normal en un "
    "mercado; estas cifras orientan la revisión y no indican coordinación."
)

Dossier = dict[str, Any]


def _records(con: duckdb.DuckDBPyConnection, query: str, parameters: list[Any]) -> list[Dossier]:
    cursor = con.execute(query, parameters)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def top_case_ids(settings: Settings, limit: int) -> list[str]:
    """The highest-scoring cases, largest amount first among equal scores."""
    cases = settings.detection_dir / CASES_NAME
    rows = duckdb.sql(
        f"select case_id from read_parquet({literal(cases)}) "
        f"order by score desc, total_amount_utm desc, case_id limit {int(limit)}"
    ).fetchall()
    return [str(row[0]) for row in rows]


def _source(settings: Settings, period: str) -> Dossier:
    year, month = period.split("-")
    partition = settings.bronze_partition(bulk.SOURCE, int(year), int(month))
    extraction = bulk.read_extraction(partition)
    if extraction is None:
        return {"periodo": period}
    return {
        "periodo": period,
        "url": extraction.url,
        "etag": extraction.etag,
        "sha256": extraction.zip_sha256,
        "extraido": extraction.extracted_at,
    }


def build(settings: Settings, rules: list[Rule], case_id: str) -> Dossier | None:
    """The dossier of one case, or None if no such case was detected."""
    detection, gold = settings.detection_dir, settings.gold_dir
    con = duckdb.connect()
    try:
        cases = _records(
            con,
            f"""
            select cases.*, units.buyer_unit_name, units.buyer_unit_rut, units.buyer_org_name,
                   units.buyer_region, suppliers.supplier_name, suppliers.supplier_rut
            from read_parquet({literal(detection / CASES_NAME)}) as cases
            left join read_parquet({literal(gold / "dim_buyer_units.parquet")}) as units
                using (buyer_unit_code)
            left join read_parquet({literal(gold / "dim_suppliers.parquet")}) as suppliers
                using (supplier_code)
            where case_id = ?
            """,
            [case_id],
        )
        orders = _records(
            con,
            f"select * from read_parquet({literal(detection / CASE_ORDERS_NAME)}) "
            "where case_id = ? order by sent_date, order_id",
            [case_id],
        )
        quotations = {}
        if (gold / QUOTATIONS_NAME).exists():
            codes = [order["quotation_code"] for order in orders if order["quotation_code"]]
            quotations = {
                row["quotation_code"]: row
                for row in _records(
                    con,
                    f"select * from read_parquet({literal(gold / QUOTATIONS_NAME)}) "
                    "where list_contains(?, quotation_code)",
                    [codes],
                )
            }
    finally:
        con.close()
    if not cases:
        return None
    case = cases[0]
    rule = next(r for r in rules if r.id == case["rule_id"] and r.version == case["rule_version"])

    signals = [
        {
            "id": name,
            "valor": round(float(case[name]), 4),
            "peso": rule.senales[name].peso,
            "aporte": round(float(case[name]) * rule.senales[name].peso, 4),
            "descripcion": rule.senales[name].descripcion,
        }
        for name in SIGNALS
    ]
    periods = sorted({str(order["source_period"]) for order in orders})
    return {
        "caso": case_id,
        "resumen": {
            "unidad_compra": {
                "codigo": case["buyer_unit_code"],
                "nombre": case["buyer_unit_name"],
                "rut": case["buyer_unit_rut"],
                "organismo": case["buyer_org_name"],
                "region": case["buyer_region"],
            },
            "proveedor": {
                "codigo": case["supplier_code"],
                "nombre": case["supplier_name"],
                "rut": case["supplier_rut"],
            },
            "producto_principal": {
                "codigo": case["main_product_code"],
                "nombre": case["main_product_name"],
            },
            "primera_orden": case["first_sent_date"].isoformat(),
            "ultima_orden": case["last_sent_date"].isoformat(),
            "ordenes": case["order_count"],
            "monto_total_clp": round(float(case["total_amount_clp"])),
            "monto_total_utm": round(float(case["total_amount_utm"]), 2),
            "umbral_utm": case["threshold_utm"],
        },
        "regla": rule.model_dump(mode="json", exclude={"senales", "atenuantes"}),
        "score": round(float(case["score"]), 4),
        "senales": signals,
        "ordenes": [
            {
                "codigo": order["order_code"],
                "id": order["order_id"],
                "enlace": order["order_url"],
                "nombre": order["order_name"],
                "cotizacion": order["quotation_code"],
                "detalle_cotizacion": _quotation(quotations.get(order["quotation_code"])),
                "estado": order["status"],
                "fecha_envio": order["sent_date"].isoformat(),
                "monto_clp": round(float(order["total_amount_clp"]), 2),
                "utm_del_mes": order["utm_clp"],
                "monto_utm": round(float(order["total_amount_utm"]), 2),
                "lineas": order["line_count"],
                "mismo_dia_que_otra": order["shares_day"],
                "mismo_monto_que_otra": order["shares_amount"],
                "cerca_del_tope": order["near_threshold"],
                "periodo_fuente": order["source_period"],
            }
            for order in orders
        ],
        "atenuantes": [
            {"id": item.id, "descripcion": item.descripcion, "estado": PENDING}
            for item in rule.atenuantes
        ],
        "vecindario_grafo": _neighborhood(settings, case_id),
        "decisiones_de_modelo": [],
        "fuentes": [_source(settings, period) for period in periods],
        "advertencia": DISCLAIMER,
    }


def _neighborhood(settings: Settings, case_id: str) -> Dossier | None:
    """What surrounds the case in the graph, if the graph has been built with it."""
    path = settings.graph_dir / CASE_NEIGHBORHOODS_NAME
    if not path.exists():
        return None
    con = duckdb.connect()
    try:
        rows = _records(
            con, f"select * from read_parquet({literal(path)}) where case_id = ?", [case_id]
        )
    finally:
        con.close()
    if not rows:
        return None
    row = rows[0]
    return {
        "cotizaciones_en_el_grafo": row["quotations"],
        "otros_proveedores_que_cotizaron": row["rival_count"],
        "principales_otros_proveedores": [
            {
                "codigo": rival["supplier_code"],
                "nombre": rival["supplier_name"],
                "cotizaciones_del_caso": rival["quotations"],
            }
            for rival in json.loads(row["rivals"])
        ],
        "casos_del_proveedor": row["supplier_cases"],
        "unidades_con_casos_del_proveedor": row["supplier_buyer_units"],
        "casos_de_la_unidad": row["buyer_unit_cases"],
        "proveedores_con_casos_en_la_unidad": row["buyer_unit_suppliers"],
        "casos_de_la_misma_unidad_y_proveedor": row["pair_cases"],
        "proveedores_con_los_que_coincidio": row["supplier_co_bidders"],
        "comunidad_de_cotizacion": row["supplier_community"],
        "proveedores_en_la_comunidad": row["supplier_community_size"],
        "posicion_pagerank": row["supplier_pagerank_rank"],
        "alcance": GRAPH_SCOPE,
    }


def _quotation(row: Dossier | None) -> Dossier | None:
    """What the Compra Ágil API says about the quotation behind an order, if fetched."""
    if row is None:
        return None
    return {
        "publicada": row["published_at"].isoformat(sep=" ", timespec="minutes"),
        "cerrada": row["closed_at"].isoformat(sep=" ", timespec="minutes"),
        "horas_abierta": round(float(row["hours_open"]), 1),
        "presupuesto_clp": row["budget_clp"],
        "presupuesto_utm": round(float(row["budget_utm"]), 2),
        "proveedores_que_cotizaron": row["bidder_count"],
        "proveedor_seleccionado": row["selected_supplier_name"],
        "seleccionado_es_menor_precio": row["selected_is_lowest"],
        # The buyer's stated reason when it declared the cheapest quote inadmissible.
        "motivo_rechazo_menor_oferta": row.get("lowest_bid_rejection"),
        "consultada": row["fetched_at"].isoformat(timespec="seconds"),
        # Two quotations with the same key asked for the same products and quantities.
        "clave_solicitud": row.get("request_key"),
        "productos_solicitados": row.get("requested_lines"),
        "solicitud": row.get("request_summary"),
        "solo_cantidades_unitarias": row.get("unit_quantities_only"),
        "mencion_del_tope": _cap_mention(row),
        # Only the names: the API answers 403 to the files and the order page asks for a
        # captcha, so the reviewer opens them by hand.
        "documentos_adjuntos": list(row.get("document_names") or []),
    }


_CAP_MENTION = re.compile(r"[^.\n*]*100\s*utm[^.\n*]*", re.IGNORECASE)


def _cap_mention(row: Dossier) -> str | None:
    """The sentence of the quotation text that names the 100 UTM cap, if any."""
    text = f"{row.get('quotation_name') or ''}\n{row.get('quotation_description') or ''}"
    found = _CAP_MENTION.search(text)
    return " ".join(found.group().split()) if found else None


def number(value: float, decimals: int = 0) -> str:
    """Chilean formatting: dot for thousands, comma for decimals."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def render_markdown(dossier: Dossier) -> str:
    summary, rule = dossier["resumen"], dossier["regla"]
    unit, supplier, product = (
        summary["unidad_compra"],
        summary["proveedor"],
        summary["producto_principal"],
    )
    until = rule["vigente_hasta"] or "la fecha"
    lines = [
        f"# Expediente {dossier['caso']}",
        "",
        f"> {dossier['advertencia']}",
        "",
        "## Resumen",
        "",
        f"- **Patrón:** {summary['ordenes']} órdenes de Compra Ágil entre el "
        f"{summary['primera_orden']} y el {summary['ultima_orden']}, ninguna sobre el tope de "
        f"{number(summary['umbral_utm'])} UTM, que suman {number(summary['monto_total_utm'], 2)} "
        f"UTM (${number(summary['monto_total_clp'])}). Es compatible con fragmentación y "
        "requiere verificación documental.",
        f"- **Unidad de compra:** {unit['nombre']} (código {unit['codigo']}, RUT {unit['rut']}), "
        f"{unit['organismo']}, {unit['region']}.",
        f"- **Proveedor:** {supplier['nombre']} (código {supplier['codigo']}, "
        f"RUT {supplier['rut']}).",
        f"- **Producto principal:** {product['nombre']} (código {product['codigo']}).",
        f"- **Score:** {number(dossier['score'], 2)} de 1.",
        "",
        "## Regla aplicada",
        "",
        f"- **Regla:** `{rule['id']}` versión {rule['version']}, vigente desde "
        f"{rule['vigente_desde']} hasta {until}.",
        f"- **Umbral:** {number(rule['umbral_utm'])} UTM.",
        "- **Norma:** " + "; ".join(rule["norma"]) + ".",
    ]
    if not rule["norma_verificada"]:
        lines.append(
            "- La cita normativa de esta versión aún no se contrasta con el texto oficial."
        )
    lines += [
        f"- **Definición:** {rule['descripcion'].strip()}",
        "",
        "## Señales",
        "",
        "| Señal | Valor | Peso | Aporte | Qué mide |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {signal['id']} | {number(signal['valor'], 2)} | {number(signal['peso'], 2)} "
        f"| {number(signal['aporte'], 3)} | {signal['descripcion']} |"
        for signal in dossier["senales"]
    ]
    lines += [
        "",
        "## Órdenes",
        "",
        "| Orden | Envío | Monto (CLP) | UTM | Cotización | Estado |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| [{order['codigo']}]({order['enlace']}) | {order['fecha_envio']} "
        f"| {number(order['monto_clp'])} | {number(order['monto_utm'], 2)} "
        f"| {order['cotizacion'] or 'sin dato'} | {order['estado']} |"
        for order in dossier["ordenes"]
    ]
    lines += ["", "## Cotizaciones de origen", ""]
    fetched = [order for order in dossier["ordenes"] if order["detalle_cotizacion"]]
    if fetched:
        lines += [
            "Según la API de Compra Ágil. Presupuesto en UTM del mes de publicación.",
            "",
            "| Cotización | Publicada | Horas abierta | Presupuesto (UTM) | Cotizaron "
            "| Seleccionado | ¿Menor precio? |",
            "|---|---|---|---|---|---|---|",
        ]
        for order in fetched:
            detail = order["detalle_cotizacion"]
            lowest = {True: "sí", False: "no", None: "sin dato"}[
                detail["seleccionado_es_menor_precio"]
            ]
            lines.append(
                f"| {order['cotizacion']} | {detail['publicada']} "
                f"| {number(detail['horas_abierta'], 1)} "
                f"| {number(detail['presupuesto_utm'], 2)} "
                f"| {detail['proveedores_que_cotizaron']} "
                f"| {detail['proveedor_seleccionado'] or 'sin dato'} | {lowest} |"
            )
        rejected = [
            f"- {order['cotizacion']}: {detail['motivo_rechazo_menor_oferta']}"
            for order in fetched
            if (detail := order["detalle_cotizacion"]).get("motivo_rechazo_menor_oferta")
        ]
        if rejected:
            lines += [
                "",
                "Menor oferta declarada inadmisible por el comprador, con su motivo:",
                "",
                *rejected,
            ]
        attached = [
            f"- {order['cotizacion']}: {'; '.join(detail['documentos_adjuntos'])}"
            for order in fetched
            if (detail := order["detalle_cotizacion"]).get("documentos_adjuntos")
        ]
        if attached:
            lines += [
                "",
                "Documentos adjuntos que lista la API (solo el nombre; se abren a mano en "
                "Mercado Público):",
                "",
                *attached,
            ]
    missing = len(dossier["ordenes"]) - len(fetched)
    if missing:
        lines += [
            "",
            f"Sin detalle de cotización para {missing} orden(es): no se ha consultado "
            "la API, la orden no nombra su cotización o la API no la tiene.",
        ]
    lines += ["", "## Atenuantes por revisar", ""]
    lines += [
        f"- {item['descripcion']} Estado: {item['estado']}." for item in dossier["atenuantes"]
    ]
    lines += ["", "## Vecindario en el grafo", "", *_neighborhood_lines(dossier), ""]
    lines += [
        "## Decisiones de modelo",
        "",
        "Ninguna: este caso proviene solo de la regla determinística.",
        "",
        "## Fuentes",
        "",
    ]
    lines += [
        f"- Descarga masiva {source['periodo']}: {source.get('url', 'sin metadatos')} "
        f"(ETag {source.get('etag')}, SHA-256 {source.get('sha256')}, "
        f"extraído {source.get('extraido')})."
        for source in dossier["fuentes"]
    ]
    return "\n".join(lines) + "\n"


def _neighborhood_lines(dossier: Dossier) -> list[str]:
    graph = dossier["vecindario_grafo"]
    if graph is None:
        return ["No disponible: el grafo no se ha construido o no incluye este caso."]
    lines = [
        f"- Casos del mismo proveedor en el grafo: {graph['casos_del_proveedor']}, en "
        f"{graph['unidades_con_casos_del_proveedor']} unidad(es) de compra; "
        f"{graph['casos_de_la_misma_unidad_y_proveedor']} con esta misma unidad.",
        f"- Casos de la misma unidad de compra: {graph['casos_de_la_unidad']}, con "
        f"{graph['proveedores_con_casos_en_la_unidad']} proveedor(es).",
        f"- Cotizaciones del caso en el grafo: {graph['cotizaciones_en_el_grafo']}; otros "
        f"proveedores que cotizaron en ellas: {graph['otros_proveedores_que_cotizaron']}.",
    ]
    lines += [
        f"  - {rival['nombre']} (código {rival['codigo']}): "
        f"{rival['cotizaciones_del_caso']} cotización(es) del caso."
        for rival in graph["principales_otros_proveedores"]
    ]
    if graph["proveedores_en_la_comunidad"] is not None:
        lines.append(
            f"- El proveedor coincidió con {graph['proveedores_con_los_que_coincidio']} "
            "proveedor(es) en las cotizaciones del grafo; su comunidad de cotización "
            f"reúne a {graph['proveedores_en_la_comunidad']}."
        )
    return [*lines, "", graph["alcance"]]


def write(settings: Settings, rules: list[Rule], case_ids: list[str]) -> list[Path]:
    """Write `<case>.json` and `<case>.md` for each case. Returns the JSON paths."""
    settings.dossiers_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for case_id in case_ids:
        dossier = build(settings, rules, case_id)
        if dossier is None:
            raise KeyError(f"no detected case with id {case_id}")
        path = settings.dossiers_dir / f"{case_id}.json"
        path.write_text(json.dumps(dossier, ensure_ascii=False, indent=2), encoding="utf-8")
        path.with_suffix(".md").write_text(render_markdown(dossier), encoding="utf-8")
        written.append(path)
    return written
