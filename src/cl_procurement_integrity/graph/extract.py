"""What goes into the graph, read from gold and the detected cases.

The graph is focused, not a copy of the warehouse: the cases scoring at least
`min_score`, their orders, every quotation fetched from the API with its bids, and
the buyer units and suppliers those touch. Each table here is one node label or one
relationship type, with the Cypher that loads it, so the loader can check that
Neo4j ends up holding exactly the rows that were extracted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection.fragmentation import CASE_ORDERS_NAME, CASES_NAME
from cl_procurement_integrity.sql import literal

Row = dict[str, Any]


@dataclass(frozen=True)
class Table:
    """Rows of one node label or relationship type and the statement that loads them."""

    name: str
    kind: str  # "node" or "relationship"
    cypher: str  # run as `UNWIND $rows AS row <cypher>`
    rows: list[Row]


# Unique key of every node label; the loader turns these into constraints.
NODE_KEYS = {
    "BuyerUnit": "code",
    "Supplier": "code",
    "Quotation": "code",
    "Order": "id",
    "Case": "id",
}

_SCOPE_SQL = """
create temp table scoped_cases as
select * from cases where score >= $min_score;

create temp table graph_quotations as
select * from quotations;

-- Orders of the scoped cases, plus the orders the fetched quotations ended in.
create temp table graph_orders as
select
    orders.order_id, orders.order_code, orders.order_url, orders.sent_date,
    orders.total_amount_clp, orders.total_amount_utm, orders.buyer_unit_code,
    orders.supplier_code, orders.main_product_name
from orders
where orders.order_id in (
    select order_id from case_orders semi join scoped_cases using (case_id)
    union
    select order_id from graph_quotations where order_id is not null
);

-- One row per supplier and quotation: a supplier can send several bids to one process.
create temp table graph_bids as
select
    supplier_code,
    quotation_code,
    any_value(supplier_name) as supplier_name,
    any_value(supplier_rut) as supplier_rut,
    count(*) as bids,
    min(total_amount) as lowest_total_amount,
    bool_or(is_selected) as selected
from bids
where supplier_code is not null
group by supplier_code, quotation_code;
"""

_TABLES: list[tuple[str, str, str, str]] = [
    (
        "BuyerUnit",
        "node",
        "CREATE (n:BuyerUnit) SET n = row",
        """
        select
            buyer_unit_code as code, buyer_unit_name as name, buyer_org_name as org_name,
            buyer_sector as sector, buyer_region as region
        from units
        where buyer_unit_code in (select buyer_unit_code from graph_orders)
        order by code
        """,
    ),
    (
        "Supplier",
        "node",
        "CREATE (n:Supplier) SET n = row",
        """
        with seen as (
            select supplier_code from graph_orders where supplier_code is not null
            union
            select supplier_code from graph_bids
        ),

        -- A supplier that only quoted is not in the bulk files: the API names it.
        from_bids as (
            select supplier_code, any_value(supplier_name) as name, any_value(supplier_rut) as rut
            from graph_bids
            group by supplier_code
        )

        select
            seen.supplier_code as code,
            coalesce(suppliers.supplier_name, from_bids.name) as name,
            coalesce(suppliers.supplier_rut, from_bids.rut) as rut,
            suppliers.supplier_code is not null as in_bulk_files
        from seen
        left join suppliers using (supplier_code)
        left join from_bids using (supplier_code)
        order by code
        """,
    ),
    (
        "Quotation",
        "node",
        "CREATE (n:Quotation) SET n = row",
        """
        select
            quotation_code as code, quotation_name as name, published_at, closed_at,
            hours_open, budget_utm, bidder_count, selected_is_lowest
        from graph_quotations
        order by code
        """,
    ),
    (
        "Order",
        "node",
        "CREATE (n:Order) SET n = row",
        """
        select
            order_id as id, order_code as code, order_url as url, sent_date,
            total_amount_clp, total_amount_utm, main_product_name
        from graph_orders
        order by id
        """,
    ),
    (
        "Case",
        "node",
        "CREATE (n:Case) SET n = row",
        """
        select
            case_id as id, rule_id, rule_version, score, order_count, total_amount_utm,
            first_sent_date, last_sent_date, main_product_name
        from scoped_cases
        order by id
        """,
    ),
    (
        "ISSUED",
        "relationship",
        "MATCH (a:BuyerUnit {code: row.buyer_unit_code}) MATCH (b:Order {id: row.order_id}) "
        "CREATE (a)-[:ISSUED]->(b)",
        "select buyer_unit_code, order_id from graph_orders order by order_id",
    ),
    (
        "AWARDED_TO",
        "relationship",
        "MATCH (a:Order {id: row.order_id}) MATCH (b:Supplier {code: row.supplier_code}) "
        "CREATE (a)-[:AWARDED_TO]->(b)",
        """
        select order_id, supplier_code from graph_orders
        where supplier_code is not null order by order_id
        """,
    ),
    (
        "FROM_QUOTATION",
        "relationship",
        "MATCH (a:Order {id: row.order_id}) MATCH (b:Quotation {code: row.quotation_code}) "
        "CREATE (a)-[:FROM_QUOTATION]->(b)",
        """
        select order_id, quotation_code from graph_quotations
        where order_id in (select order_id from graph_orders)
        order by quotation_code
        """,
    ),
    (
        "REQUESTED",
        "relationship",
        "MATCH (a:BuyerUnit {code: row.buyer_unit_code}) "
        "MATCH (b:Quotation {code: row.quotation_code}) "
        "CREATE (a)-[:REQUESTED]->(b)",
        """
        select graph_orders.buyer_unit_code, graph_quotations.quotation_code
        from graph_quotations
        inner join graph_orders using (order_id)
        order by quotation_code
        """,
    ),
    (
        "BID_ON",
        "relationship",
        "MATCH (a:Supplier {code: row.supplier_code}) "
        "MATCH (b:Quotation {code: row.quotation_code}) "
        "CREATE (a)-[:BID_ON {bids: row.bids, lowest_total_amount: row.lowest_total_amount, "
        "selected: row.selected}]->(b)",
        """
        select supplier_code, quotation_code, bids, lowest_total_amount, selected
        from graph_bids
        where quotation_code in (select quotation_code from graph_quotations)
        order by quotation_code, supplier_code
        """,
    ),
    (
        "INCLUDES",
        "relationship",
        "MATCH (a:Case {id: row.case_id}) MATCH (b:Order {id: row.order_id}) "
        "CREATE (a)-[:INCLUDES]->(b)",
        """
        select case_id, order_id from case_orders semi join scoped_cases using (case_id)
        order by case_id, order_id
        """,
    ),
]


def _rows(con: duckdb.DuckDBPyConnection, query: str) -> list[Row]:
    cursor = con.execute(query)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def extract(settings: Settings, *, min_score: float) -> list[Table]:
    """Every node and relationship of the graph, nodes first."""
    gold, silver, detection = settings.gold_dir, settings.silver_dir, settings.detection_dir
    sources = {
        "cases": detection / CASES_NAME,
        "case_orders": detection / CASE_ORDERS_NAME,
        "orders": gold / "fct_purchase_orders.parquet",
        "units": gold / "dim_buyer_units.parquet",
        "suppliers": gold / "dim_suppliers.parquet",
        "quotations": gold / "fct_quotations.parquet",
        "bids": silver / "quotation_bids.parquet",
    }
    con = duckdb.connect()
    try:
        for name, path in sources.items():
            con.execute(f"create view {name} as select * from read_parquet({literal(path)})")
        for statement in _SCOPE_SQL.split(";"):
            if statement.strip():
                parameters = {"min_score": min_score} if "$min_score" in statement else {}
                con.execute(statement, parameters)
        return [
            Table(name, kind, cypher, _rows(con, query)) for name, kind, cypher, query in _TABLES
        ]
    finally:
        con.close()
