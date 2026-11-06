import dagster as dg

from cl_procurement_integrity.ingest.api import BULK_WINDOW_END_HOUR, BULK_WINDOW_START_HOUR
from cl_procurement_integrity.orchestration.definitions import TIMEZONE, defs

API_ASSETS = {"compra_agil_changes", "quotation_details"}


def _asset_names(job_name: str) -> set[str]:
    job = defs.resolve_job_def(job_name)
    return {key.to_user_string() for key in job.asset_layer.executable_asset_keys}


def test_definitions_load() -> None:
    dg.Definitions.validate_loadable(defs)


def test_api_assets_only_run_in_the_night_job() -> None:
    assert _asset_names("nightly_api") >= API_ASSETS
    assert not _asset_names("daily_refresh") & API_ASSETS


def test_the_night_schedule_starts_inside_the_bulk_window() -> None:
    schedule = defs.resolve_schedule_def("nightly_api_schedule")
    assert isinstance(schedule.cron_schedule, str)
    minute, hour = schedule.cron_schedule.split()[:2]

    assert schedule.execution_timezone == TIMEZONE
    assert int(hour) >= BULK_WINDOW_START_HOUR or int(hour) < BULK_WINDOW_END_HOUR
    assert int(minute) == 30
