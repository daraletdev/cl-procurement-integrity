"""Rebuild the Neo4j graph from the extracted tables.

The graph is always rebuilt whole: it is small and derived, so there is nothing to
merge with. Batches go in one at a time, each in its own transaction, and the load
ends by counting what Neo4j holds against what was extracted. A relationship whose
end node is missing is not created, and that count is what catches it.
"""

from __future__ import annotations

import logging

from neo4j import Driver, GraphDatabase

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.graph.extract import NODE_KEYS, Table

logger = logging.getLogger(__name__)

BATCH_SIZE = 5000


class LoadMismatch(Exception):
    """Neo4j does not hold the rows that were extracted."""


def connect(settings: Settings) -> Driver:
    if settings.neo4j_password is None:
        raise RuntimeError("NEO4J_PASSWORD is not set; add it to .env")
    auth = (settings.neo4j_user, settings.neo4j_password.get_secret_value())
    driver = GraphDatabase.driver(settings.neo4j_uri, auth=auth)
    driver.verify_connectivity()
    return driver


def _count(driver: Driver, table: Table) -> int:
    pattern = f"(n:{table.name})" if table.kind == "node" else f"()-[n:{table.name}]->()"
    record = driver.execute_query(f"MATCH {pattern} RETURN count(n) AS total").records[0]
    return int(record["total"])


def load(driver: Driver, tables: list[Table], *, batch_size: int = BATCH_SIZE) -> dict[str, int]:
    """Replace the graph with `tables`. Returns the number of rows loaded per table."""
    with driver.session() as session:
        session.run(
            "MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS OF 10000 ROWS"
        ).consume()
        for label, key in NODE_KEYS.items():
            session.run(
                f"CREATE CONSTRAINT {label.lower()}_{key} IF NOT EXISTS "
                f"FOR (n:{label}) REQUIRE n.{key} IS UNIQUE"
            ).consume()
    driver.execute_query("CALL db.awaitIndexes()")

    loaded = {}
    for table in tables:
        for start in range(0, len(table.rows), batch_size):
            batch = table.rows[start : start + batch_size]
            driver.execute_query(f"UNWIND $rows AS row {table.cypher}", rows=batch)
        loaded[table.name] = _count(driver, table)
        logger.info("%s: %s", table.name, f"{loaded[table.name]:,}")

    mismatched = {
        table.name: (len(table.rows), loaded[table.name])
        for table in tables
        if loaded[table.name] != len(table.rows)
    }
    if mismatched:
        raise LoadMismatch(f"extracted vs loaded differ: {mismatched}")
    return loaded
