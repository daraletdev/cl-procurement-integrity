"""Annual screen over Compra Ágil purchases of one rubro (Directive 35/2025).

A case is every Compra Ágil order a buyer unit sent to one supplier in one calendar
year for one rubro, when there are enough orders, spread over enough months, and their
share in that rubro adds up to more than the cap. Cases are statistical indicators
that need documentary review, never a finding of wrongdoing.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import FACT_NAME, Summary
from cl_procurement_integrity.detection.rules import AnnualRule, load_annual_rules
from cl_procurement_integrity.sql import literal

RULES_DIR = "anual"
PREFIX = "annual_fragmentation"
CASES_NAME = f"{PREFIX}_cases.parquet"
CASE_ORDERS_NAME = f"{PREFIX}_case_orders.parquet"
LINES_NAME = "order_lines.parquet"

_OPEN_END = date(9999, 12, 31)
# Readable name of each rubro level; the category code has its own name column.
_RUBRO_NAMES = {
    "category_code": "category_name",
    "rubro_n1": "rubro_n1",
    "rubro_n2": "rubro_n2",
    "rubro_n3": "rubro_n3",
}


def parameters(rule: AnnualRule) -> dict[str, Any]:
    return {
        "order_type": rule.parametros.tipo_orden,
        "valid_from": rule.vigente_desde,
        "valid_to": rule.vigente_hasta or _OPEN_END,
        "excluded_statuses": rule.parametros.estados_excluidos,
    }


def order_rubros_sql(rule: AnnualRule) -> str:
    """Every order the rule covers, once per rubro of its lines, with the part of its
    total that the rubro takes: `rubro_amount_utm`. Needs views `fact` and `lines`."""
    level = rule.parametros.nivel_rubro  # validated against an allow-list
    name = _RUBRO_NAMES[level]
    present = " and ".join(f"{column} is not null" for column in rule.parametros.agrupar_por)
    return f"""
    with orders as (
        select *
        from fact
        where order_type = $order_type
          and sent_date between $valid_from and $valid_to
          and total_amount_utm > 0
          and cancelled_date is null
          and not list_contains($excluded_statuses, status)
          and {present}
    ),

    rubros as (
        select
            order_id,
            {level} as rubro_code,
            any_value({name}) as rubro_name,
            sum(line_net_amount) as rubro_net_amount
        from lines
        where order_id in (select order_id from orders) and {level} is not null
        group by order_id, {level}
        having sum(line_net_amount) > 0
    )

    select
        orders.*,
        year(orders.sent_date) as year,
        rubros.rubro_code,
        rubros.rubro_name,
        orders.total_amount_utm * rubros.rubro_net_amount
            / sum(rubros.rubro_net_amount) over (partition by orders.order_id)
            as rubro_amount_utm
    from orders
    inner join rubros using (order_id)
    """


def _cases_sql(rule: AnnualRule) -> str:
    group = ", ".join(rule.parametros.agrupar_por)
    key = ", ".join(f"cast({column} as varchar)" for column in rule.parametros.agrupar_por)
    return f"""
    create or replace temp table rule_case_orders as
    with order_rubros as ({order_rubros_sql(rule)}),

    grouped as (
        select
            *,
            count(distinct order_id) over yearly as order_count,
            count(distinct month(sent_date)) over yearly as month_count,
            sum(rubro_amount_utm) over yearly as amount_utm
        from order_rubros
        window yearly as (partition by {group}, rubro_code, year)
    )

    select
        'ANUAL-' || upper(left(
            sha256(concat_ws('|', $rule_id, $rule_version, {key}, rubro_code, year)), 12
        )) as case_id,
        $rule_id as rule_id,
        $rule_version as rule_version,
        $threshold as threshold_utm,
        *,
        total_amount_utm >= $at_cap * $threshold as at_cap
    from grouped
    where order_count >= $min_orders and month_count >= $min_months and amount_utm > $threshold
    """


_CASES_SQL = """
select
    case_id,
    any_value(rule_id) as rule_id,
    any_value(rule_version) as rule_version,
    any_value(threshold_utm) as threshold_utm,
    any_value(year) as year,
    any_value(buyer_unit_code) as buyer_unit_code,
    any_value(buyer_org_code) as buyer_org_code,
    any_value(supplier_code) as supplier_code,
    any_value(rubro_code) as rubro_code,
    any_value(rubro_name) as rubro_name,
    min(sent_date) as first_sent_date,
    max(sent_date) as last_sent_date,
    count(*) as order_count,
    any_value(month_count) as month_count,
    sum(rubro_amount_utm) as amount_utm,
    avg(at_cap::int) as at_cap_share,
    avg(at_cap::int) >= any_value(priority_share) as is_priority
from all_case_orders
group by case_id
"""

_CASE_ORDERS_SQL = """
select
    case_id, order_id, order_code, order_url, order_name, quotation_code, status, sent_date,
    total_amount_clp, utm_clp, total_amount_utm, rubro_amount_utm, at_cap, source_period
from all_case_orders
"""


def detect(settings: Settings, rules: list[AnnualRule]) -> list[Summary]:
    """Run every annual rule over gold and write the cases and their orders as Parquet."""
    output = settings.detection_dir
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        connect_sources(con, settings)
        return _detect(con, output, rules)
    finally:
        con.close()


def detect_all(settings: Settings) -> list[Summary]:
    """The annual rules in their folder, if there is one."""
    directory = settings.rules_dir / RULES_DIR
    return detect(settings, load_annual_rules(directory)) if directory.is_dir() else []


def connect_sources(con: duckdb.DuckDBPyConnection, settings: Settings) -> None:
    """Views `fact` (gold orders) and `lines` (silver order lines)."""
    fact = settings.gold_dir / FACT_NAME
    lines = settings.silver_dir / LINES_NAME
    con.execute(f"create view fact as select * from read_parquet({literal(fact)})")
    con.execute(f"create view lines as select * from read_parquet({literal(lines)})")


def _detect(con: duckdb.DuckDBPyConnection, output: Path, rules: list[AnnualRule]) -> list[Summary]:
    summaries = []
    for index, rule in enumerate(rules):
        con.execute(
            _cases_sql(rule),
            {
                **parameters(rule),
                "rule_id": rule.id,
                "rule_version": rule.version,
                "threshold": rule.umbral_utm,
                "min_orders": rule.parametros.min_ordenes,
                "min_months": rule.parametros.min_meses,
                "at_cap": rule.parametros.cercania_al_tope,
            },
        )
        action = (
            "create temp table all_case_orders as" if index == 0 else "insert into all_case_orders"
        )
        con.execute(
            f"{action} select *, {rule.parametros.proporcion_prioritaria} as priority_share "
            "from rule_case_orders"
        )
        counts = con.execute(
            "select count(distinct case_id), count(*) from rule_case_orders"
        ).fetchone()
        assert counts is not None
        summaries.append(Summary(rule.key, int(counts[0]), int(counts[1])))

    if not rules:
        return summaries
    for query, name in ((_CASES_SQL, CASES_NAME), (_CASE_ORDERS_SQL, CASE_ORDERS_NAME)):
        con.execute(
            f"copy ({query}) to {literal(output / name)} (format parquet, compression zstd)"
        )
    return summaries
