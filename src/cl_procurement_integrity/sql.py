"""Small helpers for building DuckDB statements."""

from pathlib import Path

import duckdb


def literal(value: str | Path) -> str:
    """A quoted SQL string, for statements that do not accept bound parameters."""
    return "'" + str(value).replace("'", "''") + "'"


def parquet_or_empty(
    con: duckdb.DuckDBPyConnection, name: str, path: Path, columns: dict[str, str]
) -> None:
    """Expose `path` as `name`, or an empty table with `columns` when it does not exist."""
    if path.exists():
        con.execute(f"create view {name} as select * from read_parquet({literal(path)})")
        return
    definition = ", ".join(f"{column} {kind}" for column, kind in columns.items())
    con.execute(f"create temp table {name} ({definition})")
