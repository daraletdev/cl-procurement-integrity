"""Build silver and gold from bronze with dbt, and run its data tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import duckdb

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.ingest import compra_agil

# Must match the path in dbt/profiles.yml.
WAREHOUSE_NAME = "warehouse.duckdb"
# Models that read Compra Ágil API responses instead of the bulk files.
API_MODELS = "path:models/compra_agil"


def has_api_details(settings: Settings) -> bool:
    details = settings.bronze_dir / compra_agil.DETAIL_SOURCE
    return any(details.glob("fetched=*/*.parquet"))


def build(
    settings: Settings, *, select: list[str] | None = None, exclude: list[str] | None = None
) -> int:
    """Run `dbt build` and return its exit code.

    The API models are left out while no API response has been stored: there is
    nothing for them to read.
    """
    data_dir = settings.data_dir.resolve()
    for folder in (settings.silver_dir, settings.gold_dir, settings.data_dir / "tmp"):
        folder.mkdir(parents=True, exist_ok=True)

    dbt_dir = str(settings.dbt_dir.resolve())
    command = [sys.executable, "-m", "dbt.cli.main", "build"]
    command += ["--project-dir", dbt_dir, "--profiles-dir", dbt_dir]
    excluded = list(exclude or [])
    if not has_api_details(settings) and API_MODELS not in excluded:
        excluded.append(API_MODELS)
    if select:
        command += ["--select", *select]
    if excluded:
        command += ["--exclude", *excluded]
    env = {**os.environ, "CPI_DATA_DIR": str(data_dir)}
    code = subprocess.run(command, env=env, check=False).returncode
    _compact(data_dir / WAREHOUSE_NAME)
    return code


def _compact(warehouse: Path) -> None:
    """Rewrite the dbt catalog file without the space its staging tables left behind.

    External models are built as tables and then moved to Parquet, and DuckDB never
    shrinks a file: after a full build the catalog holds gigabytes of free blocks.
    """
    if not warehouse.exists():
        return
    fresh = warehouse.with_name(warehouse.name + ".compact")
    fresh.unlink(missing_ok=True)
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{warehouse}' AS old (READ_ONLY)")
        con.execute(f"ATTACH '{fresh}' AS fresh")
        con.execute("COPY FROM DATABASE old TO fresh")
    finally:
        con.close()
    fresh.replace(warehouse)
