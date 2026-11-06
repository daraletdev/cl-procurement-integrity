"""Purchase-splitting screen over `gold.fct_purchase_orders`.

A case is a run of orders that share the rule's grouping columns, each sent within
the rule's window of the previous one, each at or under the threshold, and adding up
to more than it. Cases are statistical indicators that need documentary review, never
a finding of wrongdoing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.rules import SIGNALS, Rule, load_rules
from cl_procurement_integrity.sql import literal

PREFIX = "fragmentation"
CASES_NAME = f"{PREFIX}_cases.parquet"
CASE_ORDERS_NAME = f"{PREFIX}_case_orders.parquet"
# The wider rule (same supplier, any product) lives apart: its own folder of rules and
# its own output files, so the reports, graph and API loads keep reading the main rule.
SUPPLIER_RULES_DIR = "proveedor"
SUPPLIER_PREFIX = "supplier_fragmentation"
FACT_NAME = "fct_purchase_orders.parquet"
LINES_NAME = "order_lines.parquet"
# An order "at the cap" totals at least this share of the threshold.
NEAR_THRESHOLD = 0.9
# A case is a priority when at least this many of its orders at the cap are identical
# (same products, quantities and line amounts) and were sent on the same day. Chosen
# from the manual review: see docs/validacion/priorizacion.md.
PRIORITY_IDENTICAL_ORDERS = 2

# A rule with no end date still needs an upper bound for the query.
_OPEN_END = date(9999, 12, 31)


@dataclass(frozen=True)
class Summary:
    rule: str
    cases: int
    orders: int


def _runs_sql(rule: Rule) -> str:
    """Orders of every run found by `rule`, one row per order, as table `run_orders`."""
    group = ", ".join(rule.parametros.agrupar_por)  # validated against an allow-list
    present = " and ".join(f"{column} is not null" for column in rule.parametros.agrupar_por)
    score = " + ".join(f"{rule.senales[name].peso} * {name}" for name in SIGNALS)
    return f"""
    create or replace temp table run_orders as
    with eligible as (
        select *
        from fact
        where order_type = $order_type
          and sent_date between $valid_from and $valid_to
          and total_amount_utm > 0
          and total_amount_utm <= $threshold
          and cancelled_date is null
          and not list_contains($excluded_statuses, status)
          and {present}
    ),

    marked as (
        select
            *,
            case
                when date_diff('day', lag(sent_date) over run_order, sent_date) <= $window_days
                    then 0
                else 1
            end as starts_run
        from eligible
        window run_order as (partition by {group} order by sent_date, order_id)
    ),

    numbered as (
        select
            *,
            sum(starts_run) over (partition by {group} order by sent_date, order_id) as run_number
        from marked
    ),

    described as (
        select
            *,
            count(*) over (partition by {group}, run_number, sent_date) > 1 as shares_day,
            count(*) over (partition by {group}, run_number, round(total_amount_clp)) > 1
                as shares_amount,
            total_amount_utm >= $near_threshold * $threshold as near_threshold,
            count(*) over run as order_count,
            sum(total_amount_utm) over run as run_amount_utm,
            min(order_id) over run as first_order_id
        from numbered
        window run as (partition by {group}, run_number)
    ),

    kept as (
        select *
        from described
        where order_count >= $min_orders and run_amount_utm > $threshold
    ),

    signals as (
        select
            {group}, run_number,
            least(1.0, (any_value(run_amount_utm) / $threshold - 1) / 4) as exceso_sobre_umbral,
            avg(shares_day::int) as ordenes_mismo_dia,
            avg(near_threshold::int) as cercania_al_tope,
            avg(shares_amount::int) as montos_identicos,
            least(1.0, (count(*) - 1) / 9) as cantidad_ordenes
        from kept
        group by {group}, run_number
    )

    select
        'FRAG-' || upper(left(
            sha256(concat_ws('|', $rule_id, $rule_version, kept.first_order_id)), 12
        )) as case_id,
        $rule_id as rule_id,
        $rule_version as rule_version,
        $threshold as threshold_utm,
        kept.* exclude (starts_run, run_number, first_order_id),
        signals.* exclude ({group}, run_number),
        {score} as score
    from kept
    inner join signals using ({group}, run_number)
    """


_CASES_SQL = f"""
select
    case_id,
    any_value(rule_id) as rule_id,
    any_value(rule_version) as rule_version,
    any_value(threshold_utm) as threshold_utm,
    any_value(buyer_unit_code) as buyer_unit_code,
    any_value(buyer_org_code) as buyer_org_code,
    any_value(supplier_code) as supplier_code,
    any_value(main_product_code) as main_product_code,
    any_value(main_product_name) as main_product_name,
    min(sent_date) as first_sent_date,
    max(sent_date) as last_sent_date,
    count(*) as order_count,
    sum(total_amount_clp) as total_amount_clp,
    sum(total_amount_utm) as total_amount_utm,
    {", ".join(f"any_value({name}) as {name}" for name in SIGNALS)},
    any_value(score) as score,
    -- Largest group of identical orders at the cap sent on the same day; null when the
    -- order lines were not available to compare them.
    case when $lines_available then coalesce(max(identical_same_day) filter (near_threshold), 0)
    end as identical_orders,
    $lines_available and coalesce(max(identical_same_day) filter (near_threshold), 0)
        >= $priority_identical as is_priority
from case_orders_keyed
group by case_id
"""

_CASE_ORDERS_SQL = """
select
    case_id, order_id, order_code, order_url, order_name, quotation_code, status,
    sent_date, total_amount_clp, utm_clp, total_amount_utm, line_count,
    shares_day, shares_amount, near_threshold, identical_same_day, order_key, source_period
from case_orders_keyed
"""

# What each order bought, as one comparable key: products, quantities and line amounts.
_ORDER_KEYS_SQL = """
create or replace temp table order_keys as
select
    order_id,
    md5(string_agg(
        concat_ws(':', product_code, quantity::varchar, round(line_net_amount)::varchar),
        '|' order by product_code, quantity, line_net_amount
    )) as order_key
from lines
where order_id in (select order_id from all_run_orders)
group by order_id
"""

# How many orders of the same case were identical to each one and sent the same day.
_KEYED_SQL = """
create or replace temp table case_orders_keyed as
select
    all_run_orders.*,
    order_keys.order_key,
    case when $lines_available then
        count(order_keys.order_key) over (
            partition by all_run_orders.case_id, all_run_orders.sent_date, order_keys.order_key
        )
    end as identical_same_day
from all_run_orders
left join order_keys using (order_id)
"""


def case_order_values(
    settings: Settings,
    column: str,
    *,
    min_score: float,
    rule_version: int | None = None,
    limit: int | None = None,
    priority: bool = False,
) -> list[str]:
    """Distinct values of a case-order column (`order_code`, `quotation_code`) for cases
    scoring at least `min_score`, highest-scoring cases first. With `priority`, for the
    priority cases instead, whatever their score."""
    if column not in ("order_code", "quotation_code"):
        raise ValueError(f"unsupported column {column!r}")
    cases = settings.detection_dir / CASES_NAME
    orders = settings.detection_dir / CASE_ORDERS_NAME
    rows = duckdb.execute(
        f"""
        select {column}
        from read_parquet({literal(orders)}) as orders
        inner join read_parquet({literal(cases)}) as cases using (case_id)
        where (case when ? then coalesce(cases.is_priority, false) else cases.score >= ? end)
          and {column} is not null
          and (? is null or cases.rule_version = ?)
        group by {column}
        order by max(cases.score) desc, max(cases.total_amount_utm) desc, {column}
        """,
        [priority, min_score, rule_version, rule_version],
    ).fetchall()
    values = [str(row[0]) for row in rows]
    return values if limit is None else values[:limit]


def detect(settings: Settings, rules: list[Rule], *, prefix: str = PREFIX) -> list[Summary]:
    """Run every rule over gold and write the cases and their orders as Parquet, in
    `<prefix>_cases.parquet` and `<prefix>_case_orders.parquet`."""
    output = settings.detection_dir
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        lines = settings.silver_dir / LINES_NAME
        return _detect(con, settings.gold_dir / FACT_NAME, output, rules, prefix, lines=lines)
    finally:
        con.close()


def detect_all(settings: Settings) -> list[Summary]:
    """The main rule and, when its folder exists, the wider supplier rule."""
    summaries = detect(settings, load_rules(settings.rules_dir))
    supplier_rules = settings.rules_dir / SUPPLIER_RULES_DIR
    if supplier_rules.is_dir():
        summaries += detect(settings, load_rules(supplier_rules), prefix=SUPPLIER_PREFIX)
    return summaries


def _detect(
    con: duckdb.DuckDBPyConnection,
    fact: Path,
    output: Path,
    rules: list[Rule],
    prefix: str = PREFIX,
    *,
    lines: Path | None = None,
) -> list[Summary]:
    """Without `lines` (silver order lines) the cases are the same, but identical orders
    cannot be compared: `identical_orders` is null and no case is a priority."""
    con.execute(f"create view fact as select * from read_parquet({literal(fact)})")
    summaries = []
    for index, rule in enumerate(rules):
        con.execute(
            _runs_sql(rule),
            {
                "rule_id": rule.id,
                "rule_version": rule.version,
                "threshold": rule.umbral_utm,
                "order_type": rule.parametros.tipo_orden,
                "valid_from": rule.vigente_desde,
                "valid_to": rule.vigente_hasta or _OPEN_END,
                "window_days": rule.parametros.ventana_dias,
                "min_orders": rule.parametros.min_ordenes,
                "excluded_statuses": rule.parametros.estados_excluidos,
                "near_threshold": NEAR_THRESHOLD,
            },
        )
        action = (
            "create temp table all_run_orders as" if index == 0 else "insert into all_run_orders"
        )
        con.execute(f"{action} select * from run_orders")
        counts = con.execute("select count(distinct case_id), count(*) from run_orders").fetchone()
        assert counts is not None
        summaries.append(Summary(rule.key, int(counts[0]), int(counts[1])))

    if not rules:
        return summaries
    lines_available = lines is not None and lines.exists()
    if lines is not None and lines_available:
        con.execute(f"create view lines as select * from read_parquet({literal(lines)})")
        con.execute(_ORDER_KEYS_SQL)
    else:
        con.execute("create temp table order_keys (order_id bigint, order_key varchar)")
    con.execute(_KEYED_SQL, {"lines_available": lines_available})
    names = (f"{prefix}_cases.parquet", f"{prefix}_case_orders.parquet")
    parameters = {
        "lines_available": lines_available,
        "priority_identical": PRIORITY_IDENTICAL_ORDERS,
    }
    for query, name in zip((_CASES_SQL, _CASE_ORDERS_SQL), names, strict=True):
        con.execute(
            f"copy ({query}) to {literal(output / name)} (format parquet, compression zstd)",
            parameters if "$" in query else None,
        )
    return summaries
