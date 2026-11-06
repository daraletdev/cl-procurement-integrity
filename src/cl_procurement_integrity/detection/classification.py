"""Classification of the main-rule fragmentation cases into reading levels.

Each case gets one level, from deterministic signals that the manual review showed to
matter, and the list of signals that put it there:

- `explicacion_visible`: half or more of its orders name a patient, the usual reason to
  buy in parts.
- `patron_fuerte`: identical orders sent the same day each at the cap (`is_priority`),
  identical requests published the same day each with its budget at the cap, or a text
  that names the cap.
- `patron_compatible`: the same purchase repeated: identical orders the same day at any
  amount, identical orders on different days, or identical requests on any day.
- `sin_evidencia_suficiente`: none of the above.

The levels describe how closely the public data match purchase splitting. They are
statistical indicators that need documentary review, never a finding of wrongdoing.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import (
    CASE_ORDERS_NAME,
    CASES_NAME,
    NEAR_THRESHOLD,
    PRIORITY_IDENTICAL_ORDERS,
)
from cl_procurement_integrity.schemas.gold import FCT_QUOTATIONS_COLUMNS
from cl_procurement_integrity.sql import literal, parquet_or_empty

VERSION = 1
CLASSES_NAME = "fragmentation_case_classes.parquet"
ORDERS_NAME = "orders.parquet"
QUOTATIONS_NAME = "fct_quotations.parquet"

STRONG = "patron_fuerte"
COMPATIBLE = "patron_compatible"
EXPLAINED = "explicacion_visible"
INSUFFICIENT = "sin_evidencia_suficiente"
LEVELS = (STRONG, COMPATIBLE, EXPLAINED, INSUFFICIENT)
LEVEL_LABELS = {
    STRONG: "Patrón fuerte",
    COMPATIBLE: "Patrón compatible",
    EXPLAINED: "Explicación visible",
    INSUFFICIENT: "Sin evidencia suficiente",
}

# Words in the order name or text that point to a purchase per patient. "Ficha técnica"
# (a product data sheet) is removed first: only a patient's "ficha" counts.
PATIENT_PATTERN = r"paciente|pcte|ficha"
DATASHEET_PATTERN = r"ficha\s*t[eé]cnica"
# Share of a case's orders that must name patients for the case to count as explained.
PATIENT_SHARE = 0.5
# A text that names a Compra Ágil cap ("100 UTM", "30 UTM").
CAP_PATTERN = r"\b(30|100)\s*utm"

_CLASSES_SQL = """
with case_orders as (
    select case_orders.*, cases.threshold_utm, cases.rule_version,
        coalesce(cases.is_priority, false) as is_priority
    from read_parquet($case_orders) as case_orders
    inner join read_parquet($cases) as cases using (case_id)
),

-- The largest group of identical orders: on one day (at any amount) and on any day.
order_groups as (
    select case_id,
        max(identical_same_day) as identical_same_day,
        max(repeated) as repeated_orders
    from (
        select case_id, identical_same_day,
            count(order_key) over (partition by case_id, order_key) as repeated
        from case_orders
    )
    group by case_id
),

texts as (
    select
        case_orders.case_id,
        avg(regexp_matches(lower(texts.full_text), $patients)::int) as patient_share,
        bool_or(regexp_matches(lower(texts.full_text), $cap)) as cap_in_orders
    from case_orders
    inner join (
        select order_id,
            regexp_replace(
                lower(coalesce(order_name, '') || ' ' || coalesce(order_description, '')),
                $datasheet, '', 'g'
            ) as full_text
        from order_texts
    ) as texts using (order_id)
    group by case_orders.case_id
),

-- Requests for one unit of each product are price lists, not a quantity to buy.
requests as (
    select distinct case_orders.case_id, case_orders.threshold_utm, quotations.quotation_code,
        quotations.published_at::date as published_on, quotations.request_key,
        quotations.budget_utm, quotations.unit_quantities_only, quotations.mentions_cap
    from case_orders
    inner join quotations using (quotation_code)
),

request_groups as (
    select case_id,
        coalesce(max(same_day) filter (at_cap), 0) as identical_requests_at_cap,
        coalesce(max(any_day), 0) as repeated_requests,
        bool_or(mentions_cap) as cap_in_requests
    from (
        select case_id, mentions_cap,
            request_key is not null and not unit_quantities_only
                and budget_utm >= $near * threshold_utm as at_cap,
            case when request_key is not null and not unit_quantities_only then
                count(*) over (partition by case_id, published_on, request_key,
                    request_key is not null and not unit_quantities_only
                        and budget_utm >= $near * threshold_utm)
            end as same_day,
            case when request_key is not null and not unit_quantities_only then
                count(*) over (partition by case_id, request_key)
            end as any_day
        from requests
    )
    group by case_id
),

signals as (
    select
        cases.case_id, cases.rule_version,
        coalesce(cases.is_priority, false) as identical_orders_at_cap,
        coalesce(request_groups.identical_requests_at_cap, 0) >= $min_identical
            as identical_requests_at_cap,
        coalesce(texts.cap_in_orders, false) or coalesce(request_groups.cap_in_requests, false)
            as names_cap,
        coalesce(order_groups.identical_same_day, 0) >= $min_identical
            as identical_orders_same_day,
        coalesce(order_groups.repeated_orders, 0) >= $min_identical as repeated_orders,
        coalesce(request_groups.repeated_requests, 0) >= $min_identical as repeated_requests,
        coalesce(texts.patient_share, 0) >= $patient_share as names_patients
    from read_parquet($cases) as cases
    left join order_groups using (case_id)
    left join texts using (case_id)
    left join request_groups using (case_id)
)

select
    case_id, rule_version,
    case
        when names_patients then $explained
        when identical_orders_at_cap or identical_requests_at_cap or names_cap then $strong
        when identical_orders_same_day or repeated_orders or repeated_requests
            then $compatible
        else $insufficient
    end as classification,
    list_filter([
        case when names_patients then 'ordenes_por_paciente' end,
        case when identical_orders_at_cap then 'ordenes_identicas_mismo_dia_en_el_tope' end,
        case when identical_requests_at_cap then 'solicitudes_identicas_mismo_dia_en_el_tope' end,
        case when names_cap then 'texto_nombra_el_tope' end,
        case when identical_orders_same_day then 'ordenes_identicas_mismo_dia' end,
        case when repeated_orders then 'ordenes_identicas_repetidas' end,
        case when repeated_requests then 'solicitudes_identicas_repetidas' end
    ], signal -> signal is not null) as signals,
    $version as classification_version,
    identical_orders_at_cap, identical_requests_at_cap, names_cap, identical_orders_same_day,
    repeated_orders, repeated_requests, names_patients
from signals
order by case_id
"""


def classify(settings: Settings) -> Path:
    """Classify every main-rule case and write `fragmentation_case_classes.parquet`.

    Uses the order texts in silver and, where they have been fetched, the quotations in
    gold; without quotations the request signals are simply false."""
    detection = settings.detection_dir
    output = detection / CLASSES_NAME
    con = duckdb.connect()
    try:
        orders = settings.silver_dir / ORDERS_NAME
        con.execute(f"create view order_texts as select * from read_parquet({literal(orders)})")
        parquet_or_empty(
            con, "quotations", settings.gold_dir / QUOTATIONS_NAME, FCT_QUOTATIONS_COLUMNS
        )
        con.execute(
            f"copy ({_CLASSES_SQL}) to {literal(output)} (format parquet, compression zstd)",
            {
                "cases": str(detection / CASES_NAME),
                "case_orders": str(detection / CASE_ORDERS_NAME),
                "patients": PATIENT_PATTERN,
                "datasheet": DATASHEET_PATTERN,
                "patient_share": PATIENT_SHARE,
                "cap": CAP_PATTERN,
                "near": NEAR_THRESHOLD,
                "min_identical": PRIORITY_IDENTICAL_ORDERS,
                "explained": EXPLAINED,
                "strong": STRONG,
                "compatible": COMPATIBLE,
                "insufficient": INSUFFICIENT,
                "version": VERSION,
            },
        )
    finally:
        con.close()
    return output


def counts(settings: Settings) -> dict[int, dict[str, int]]:
    """Cases per rule version and level."""
    path = settings.detection_dir / CLASSES_NAME
    if not path.exists():
        return {}
    rows = duckdb.execute(
        f"""
        select rule_version, classification, count(*)
        from read_parquet({literal(path)})
        group by all
        """
    ).fetchall()
    found: dict[int, dict[str, int]] = {}
    for version, level, total in rows:
        found.setdefault(int(version), {})[str(level)] = int(total)
    return found
