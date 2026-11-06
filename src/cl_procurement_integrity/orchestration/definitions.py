"""The pipeline as Dagster assets.

Two schedules, both in Chile time. The morning one refreshes the bulk files and
everything derived from them; it downloads static files and uses no API quota. The
night one makes the API calls, inside the 22:00-07:00 window ChileCompra asks for.
Every asset is safe to run again: unchanged files and stored responses are skipped.

    uv run dagster dev
"""

from datetime import date, timedelta

import dagster as dg
import httpx

from cl_procurement_integrity import warehouse
from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import annual, classification, fragmentation
from cl_procurement_integrity.detection.rules import load_rules
from cl_procurement_integrity.dossiers import build as dossiers
from cl_procurement_integrity.graph import analytics as graph_analytics
from cl_procurement_integrity.graph import extract as graph_extract
from cl_procurement_integrity.graph import load as graph_load
from cl_procurement_integrity.ingest import bulk, compra_agil, utm
from cl_procurement_integrity.ingest.api import (
    ApiClient,
    Budget,
    PayloadStore,
    in_bulk_window,
    now_utc,
)

TIMEZONE = "America/Santiago"
QUOTA_NAME = "api_quota.json"
# What an API asset may request when it is run by hand outside the night window.
DAYTIME_ALLOWANCE = 50


class BulkConfig(dg.Config):
    months_back: int = 3


class QuotationsConfig(dg.Config):
    min_score: float = 0.6
    rule_version: int | None = 2


class DossiersConfig(dg.Config):
    top: int = 50


class GraphConfig(dg.Config):
    min_score: float = 0.6


def _ticket(settings: Settings) -> str:
    if settings.mp_ticket is None:
        raise dg.Failure("MP_TICKET is not set")
    return settings.mp_ticket.get_secret_value()


def _api(settings: Settings, client: httpx.Client) -> ApiClient:
    path = settings.state_dir / QUOTA_NAME
    return ApiClient(client, Budget(path, compra_agil.API, settings.mp_daily_request_limit))


@dg.asset(group_name="bronze")
def oc_bulk(config: BulkConfig) -> dg.MaterializeResult[None]:
    """Monthly purchase-order files; re-reads the latest months, which get republished."""
    settings = Settings()
    today = date.today()
    end = bulk.Period(today.year, today.month)
    start = end
    for _ in range(config.months_back - 1):
        start = (
            bulk.Period(start.year - 1, 12)
            if start.month == 1
            else bulk.Period(start.year, start.month - 1)
        )
    statuses: dict[str, str] = {}
    with httpx.Client(timeout=httpx.Timeout(30.0, read=300.0), follow_redirects=True) as client:
        for period in bulk.period_range(start, end):
            statuses[str(period)] = bulk.ingest_month(settings, client, period).status
    return dg.MaterializeResult(metadata=statuses)


@dg.asset(group_name="bronze")
def utm_series() -> dg.MaterializeResult[None]:
    """Monthly UTM values, kept as a versioned dbt seed."""
    settings = Settings()
    year = date.today().year
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        months = utm.update_seed(client, settings.dbt_dir / "seeds" / utm.SEED_NAME, year - 1, year)
    return dg.MaterializeResult(metadata={"months": months})


@dg.asset(group_name="warehouse", deps=[oc_bulk, utm_series])
def core_warehouse() -> dg.MaterializeResult[None]:
    """Silver and gold built from the bulk files, with their data tests."""
    code = warehouse.build(Settings(), exclude=[warehouse.API_MODELS])
    if code != 0:
        raise dg.Failure("dbt build failed; see its output above")
    return dg.MaterializeResult()


@dg.asset(group_name="detection", deps=[core_warehouse])
def fragmentation_cases() -> dg.MaterializeResult[None]:
    """Cases found by the versioned rules."""
    settings = Settings()
    summaries = [*fragmentation.detect_all(settings), *annual.detect_all(settings)]
    classification.classify(settings)
    return dg.MaterializeResult(metadata={summary.rule: summary.cases for summary in summaries})


@dg.asset(group_name="api", deps=[fragmentation_cases])
def quotation_details(config: QuotationsConfig) -> dg.MaterializeResult[None]:
    """Compra Ágil quotation details for the cases worth reviewing first."""
    settings = Settings()
    codes = fragmentation.case_order_values(
        settings, "quotation_code", min_score=config.min_score, rule_version=config.rule_version
    )
    store = PayloadStore(settings.bronze_dir, compra_agil.DETAIL_SOURCE)
    pending = [code for code in codes if code not in store.stored_keys()]
    if not in_bulk_window(now_utc()):
        pending = pending[:DAYTIME_ALLOWANCE]
    # A night load stops when the window closes instead of running into the day.
    bulk_load = len(pending) > DAYTIME_ALLOWANCE
    with httpx.Client(timeout=90.0) as client:
        report = compra_agil.fetch_details(
            _api(settings, client),
            store,
            _ticket(settings),
            pending,
            keep_going=(lambda: in_bulk_window(now_utc())) if bulk_load else None,
        )
    return dg.MaterializeResult(
        metadata={
            "fetched": report.fetched,
            "not_found": report.not_found,
            "pending_before": len(pending),
            "stopped": report.stopped or "",
        }
    )


@dg.asset(group_name="api")
def compra_agil_changes() -> dg.MaterializeResult[None]:
    """Stream of changed Compra Ágil processes since the last run."""
    settings = Settings()
    cursor = settings.state_dir / compra_agil.CURSOR_NAME
    until = now_utc()
    since = compra_agil.read_cursor(cursor) or until - timedelta(days=1)
    if not in_bulk_window(until):
        until = min(until, since + timedelta(hours=1))
    store = PayloadStore(settings.bronze_dir, compra_agil.CHANGES_SOURCE)
    with httpx.Client(timeout=90.0) as client:
        report = compra_agil.sync_changes(
            _api(settings, client), store, _ticket(settings), cursor, since=since, until=until
        )
    return dg.MaterializeResult(
        metadata={
            "windows": report.windows,
            "pages": report.pages,
            "reached": report.reached.isoformat(),
            "stopped": report.stopped or "",
        }
    )


@dg.asset(group_name="warehouse", deps=[quotation_details, core_warehouse])
def quotation_models() -> dg.MaterializeResult[None]:
    """Silver and gold models over the stored quotation details."""
    settings = Settings()
    if not warehouse.has_api_details(settings):
        return dg.MaterializeResult(metadata={"skipped": "no quotation details stored yet"})
    if warehouse.build(settings, select=[warehouse.API_MODELS]) != 0:
        raise dg.Failure("dbt build failed; see its output above")
    return dg.MaterializeResult()


@dg.asset(group_name="graph", deps=[fragmentation_cases, quotation_models])
def procurement_graph(config: GraphConfig) -> dg.MaterializeResult[None]:
    """The Neo4j graph, rebuilt whole from gold, and its analytics as Parquet."""
    settings = Settings()
    tables = graph_extract.extract(settings, min_score=config.min_score)
    with graph_load.connect(settings) as driver:
        loaded = graph_load.load(driver, tables)
        summary = graph_analytics.run(driver, settings.graph_dir)
    return dg.MaterializeResult(metadata={**loaded, **summary})


@dg.asset(group_name="detection", deps=[fragmentation_cases, quotation_models, procurement_graph])
def case_dossiers(config: DossiersConfig) -> dg.MaterializeResult[None]:
    """Dossiers of the highest-scoring cases."""
    settings = Settings()
    written = dossiers.write(
        settings, load_rules(settings.rules_dir), dossiers.top_case_ids(settings, config.top)
    )
    return dg.MaterializeResult(metadata={"dossiers": len(written)})


daily_refresh = dg.define_asset_job(
    "daily_refresh",
    selection=dg.AssetSelection.assets(oc_bulk, utm_series, core_warehouse, fragmentation_cases),
    description="Bulk files, warehouse and cases. Uses no API quota.",
)
nightly_api = dg.define_asset_job(
    "nightly_api",
    selection=dg.AssetSelection.assets(
        compra_agil_changes, quotation_details, quotation_models, case_dossiers
    ),
    description="API calls, inside the night window, then the models and dossiers they feed.",
)

graph_refresh = dg.define_asset_job(
    "graph_refresh",
    selection=dg.AssetSelection.assets(procurement_graph, case_dossiers),
    description="Rebuild the graph and the dossiers that quote it. Needs Neo4j running.",
)

defs = dg.Definitions(
    assets=[
        oc_bulk,
        utm_series,
        core_warehouse,
        fragmentation_cases,
        quotation_details,
        compra_agil_changes,
        quotation_models,
        procurement_graph,
        case_dossiers,
    ],
    jobs=[daily_refresh, nightly_api, graph_refresh],
    schedules=[
        dg.ScheduleDefinition(
            job=daily_refresh, cron_schedule="30 7 * * *", execution_timezone=TIMEZONE
        ),
        dg.ScheduleDefinition(
            job=nightly_api, cron_schedule="30 22 * * *", execution_timezone=TIMEZONE
        ),
    ],
)
