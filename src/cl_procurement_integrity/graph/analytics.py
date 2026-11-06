"""Graph analytics over the loaded graph, written back to Parquet.

Two suppliers are linked when they quoted in the same Compra Ágil process. Over
those links this module finds communities of suppliers that quote together and
ranks suppliers by PageRank, then describes the surroundings of every case. The
results leave Neo4j as Parquet so the dossiers do not need a running database.

The quotations in the graph are the ones behind already flagged cases, not a sample
of all processes: a community says who met whom in those processes, and is a lead
for review, never evidence of an agreement.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
from neo4j import Driver

from cl_procurement_integrity.sql import literal

SUPPLIER_METRICS_NAME = "supplier_metrics.parquet"
CASE_NEIGHBORHOODS_NAME = "case_neighborhoods.parquet"

PROJECTION = "co_bid"
# Rivals listed per case; the count of all of them is kept alongside.
MAX_RIVALS = 10

Row = dict[str, Any]


def _query(driver: Driver, cypher: str, **parameters: Any) -> list[Row]:
    return [record.data() for record in driver.execute_query(cypher, **parameters).records]


def link_co_bidders(driver: Driver) -> int:
    """Create one `CO_BID` relationship per pair of suppliers that shared a quotation."""
    rows = _query(
        driver,
        """
        MATCH (a:Supplier)-[:BID_ON]->(q:Quotation)<-[:BID_ON]-(b:Supplier)
        WHERE a.code < b.code
        WITH a, b, count(q) AS quotations
        CREATE (a)-[:CO_BID {quotations: quotations}]->(b)
        RETURN count(*) AS pairs
        """,
    )
    return int(rows[0]["pairs"])


def _drop_projection(driver: Driver) -> None:
    _query(
        driver,
        "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName",
        name=PROJECTION,
    )


def score_suppliers(driver: Driver) -> None:
    """Write `co_bid_community` and `co_bid_pagerank` on the suppliers that co-quoted."""
    _drop_projection(driver)
    # Projected in code order, so the result does not depend on the internal ids Neo4j
    # happened to give the nodes in this particular load.
    _query(
        driver,
        """
        MATCH (a:Supplier)-[r:CO_BID]->(b:Supplier)
        WITH a, b, r ORDER BY a.code, b.code
        RETURN gds.graph.project(
            $name, a, b,
            {relationshipProperties: r {.quotations}},
            {undirectedRelationshipTypes: ['*']}
        ) AS projection
        """,
        name=PROJECTION,
    )
    try:
        # One thread and a fixed seed: the same graph gives the same communities.
        _query(
            driver,
            """
            CALL gds.leiden.write($name, {
                writeProperty: 'co_bid_community', relationshipWeightProperty: 'quotations',
                randomSeed: 42, concurrency: 1
            }) YIELD communityCount RETURN communityCount
            """,
            name=PROJECTION,
        )
        _query(
            driver,
            """
            CALL gds.pageRank.write($name, {
                writeProperty: 'co_bid_pagerank', relationshipWeightProperty: 'quotations',
                concurrency: 1
            }) YIELD nodePropertiesWritten RETURN nodePropertiesWritten
            """,
            name=PROJECTION,
        )
    finally:
        _drop_projection(driver)


def supplier_metrics(driver: Driver) -> list[Row]:
    """One row per supplier that quoted: activity, co-bidders, community and rank."""
    rows = _query(
        driver,
        """
        MATCH (s:Supplier)-[b:BID_ON]->(:Quotation)
        WITH s, count(b) AS quotations, sum(CASE WHEN b.selected THEN 1 ELSE 0 END) AS selected
        RETURN
            s.code AS supplier_code, s.name AS supplier_name, quotations, selected,
            COUNT { (s)-[:CO_BID]-() } AS co_bidders,
            s.co_bid_community AS community, s.co_bid_pagerank AS pagerank
        ORDER BY supplier_code
        """,
    )
    sizes: dict[int, int] = {}
    for row in rows:
        if row["community"] is not None:
            sizes[row["community"]] = sizes.get(row["community"], 0) + 1
    ranked = sorted(
        (row for row in rows if row["pagerank"] is not None),
        key=lambda row: (-row["pagerank"], row["supplier_code"]),
    )
    ranks = {row["supplier_code"]: position for position, row in enumerate(ranked, start=1)}
    for row in rows:
        row["community_size"] = sizes.get(row["community"])
        row["pagerank_rank"] = ranks.get(row["supplier_code"])
    return rows


def case_neighborhoods(driver: Driver, suppliers: list[Row]) -> list[Row]:
    """What surrounds each case: its quotations, the rivals in them and related cases."""
    cases = _query(
        driver,
        """
        MATCH (c:Case)-[:INCLUDES]->(o:Order)
        MATCH (u:BuyerUnit)-[:ISSUED]->(o)-[:AWARDED_TO]->(s:Supplier)
        OPTIONAL MATCH (o)-[:FROM_QUOTATION]->(q:Quotation)
        RETURN c.id AS case_id, u.code AS buyer_unit_code, s.code AS supplier_code,
               count(DISTINCT o) AS orders, count(DISTINCT q) AS quotations
        ORDER BY case_id
        """,
    )
    rivals = _query(
        driver,
        """
        MATCH (c:Case)-[:INCLUDES]->(o:Order)-[:FROM_QUOTATION]->(q:Quotation)
        MATCH (o)-[:AWARDED_TO]->(s:Supplier)
        MATCH (r:Supplier)-[:BID_ON]->(q)
        WHERE r <> s
        WITH c, r, count(DISTINCT q) AS quotations
        ORDER BY quotations DESC, r.code
        RETURN c.id AS case_id,
               collect({supplier_code: r.code, supplier_name: r.name, quotations: quotations})
                   AS rivals
        """,
    )
    rivals_by_case = {row["case_id"]: row["rivals"] for row in rivals}
    metrics = {row["supplier_code"]: row for row in suppliers}

    by_supplier: dict[str, list[Row]] = {}
    by_unit: dict[str, list[Row]] = {}
    for case in cases:
        by_supplier.setdefault(case["supplier_code"], []).append(case)
        by_unit.setdefault(case["buyer_unit_code"], []).append(case)

    neighborhoods = []
    for case in cases:
        same_supplier = by_supplier[case["supplier_code"]]
        same_unit = by_unit[case["buyer_unit_code"]]
        supplier = metrics.get(case["supplier_code"], {})
        case_rivals = rivals_by_case.get(case["case_id"], [])
        neighborhoods.append(
            {
                "case_id": case["case_id"],
                "orders": case["orders"],
                "quotations": case["quotations"],
                "rival_count": len(case_rivals),
                "rivals": json.dumps(case_rivals[:MAX_RIVALS], ensure_ascii=False),
                "supplier_cases": len(same_supplier),
                "supplier_buyer_units": len({other["buyer_unit_code"] for other in same_supplier}),
                "buyer_unit_cases": len(same_unit),
                "buyer_unit_suppliers": len({other["supplier_code"] for other in same_unit}),
                "pair_cases": sum(
                    other["buyer_unit_code"] == case["buyer_unit_code"] for other in same_supplier
                ),
                "supplier_co_bidders": supplier.get("co_bidders"),
                "supplier_community": supplier.get("community"),
                "supplier_community_size": supplier.get("community_size"),
                "supplier_pagerank_rank": supplier.get("pagerank_rank"),
            }
        )
    return neighborhoods


_COLUMNS = {
    SUPPLIER_METRICS_NAME: {
        "supplier_code": "varchar",
        "supplier_name": "varchar",
        "quotations": "bigint",
        "selected": "bigint",
        "co_bidders": "bigint",
        "community": "bigint",
        "community_size": "bigint",
        "pagerank": "double",
        "pagerank_rank": "bigint",
    },
    CASE_NEIGHBORHOODS_NAME: {
        "case_id": "varchar",
        "orders": "bigint",
        "quotations": "bigint",
        "rival_count": "bigint",
        "rivals": "varchar",
        "supplier_cases": "bigint",
        "supplier_buyer_units": "bigint",
        "buyer_unit_cases": "bigint",
        "buyer_unit_suppliers": "bigint",
        "pair_cases": "bigint",
        "supplier_co_bidders": "bigint",
        "supplier_community": "bigint",
        "supplier_community_size": "bigint",
        "supplier_pagerank_rank": "bigint",
    },
}


def write_parquet(directory: Path, name: str, rows: list[Row]) -> Path:
    columns = _COLUMNS[name]
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    con = duckdb.connect()
    try:
        definition = ", ".join(f"{column} {kind}" for column, kind in columns.items())
        con.execute(f"create table output ({definition})")
        if rows:
            placeholders = ", ".join("?" for _ in columns)
            con.executemany(
                f"insert into output values ({placeholders})",
                [[row[column] for column in columns] for row in rows],
            )
        con.execute(f"copy output to {literal(target)} (format parquet, compression zstd)")
    finally:
        con.close()
    return target


def run(driver: Driver, directory: Path) -> dict[str, int]:
    """Link co-bidders, score suppliers and write both result tables."""
    pairs = link_co_bidders(driver)
    if pairs:
        score_suppliers(driver)
    suppliers = supplier_metrics(driver)
    neighborhoods = case_neighborhoods(driver, suppliers)
    write_parquet(directory, SUPPLIER_METRICS_NAME, suppliers)
    write_parquet(directory, CASE_NEIGHBORHOODS_NAME, neighborhoods)
    communities = {row["community"] for row in suppliers if (row["community_size"] or 0) > 1}
    return {
        "co_bid_pairs": pairs,
        "suppliers_quoting": len(suppliers),
        "communities_of_two_or_more": len(communities),
        "cases": len(neighborhoods),
    }
