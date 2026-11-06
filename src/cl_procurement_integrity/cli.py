"""Command-line entry point: `cpi <command>`."""

from __future__ import annotations

import argparse
import logging
import signal
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from cl_procurement_integrity import warehouse
from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.detection import (
    annual,
    baseline,
    classification,
    collusion,
    fragmentation,
)
from cl_procurement_integrity.detection.rules import load_annual_rules, load_rules
from cl_procurement_integrity.dossiers import build as dossiers
from cl_procurement_integrity.graph import analytics as graph_analytics
from cl_procurement_integrity.graph import extract as graph_extract
from cl_procurement_integrity.graph import load as graph_load
from cl_procurement_integrity.ingest import bulk, classic, compra_agil, utm
from cl_procurement_integrity.ingest.api import (
    ApiClient,
    Budget,
    FetchReport,
    PayloadStore,
    in_bulk_window,
    now_utc,
)
from cl_procurement_integrity.reports import annual as annual_report
from cl_procurement_integrity.reports import bunching as bunching_report
from cl_procurement_integrity.reports import cases as case_report
from cl_procurement_integrity.reports import review

logger = logging.getLogger("cpi")

QUOTA_NAME = "api_quota.json"
# Requests a command may make outside the 22:00-07:00 window without being a bulk load.
DAYTIME_ALLOWANCE = 50


def _ingest_bulk(args: argparse.Namespace) -> int:
    settings = Settings()
    periods = bulk.period_range(bulk.Period.parse(args.start), bulk.Period.parse(args.end))
    timeout = httpx.Timeout(30.0, read=300.0)
    failed = 0

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:

        def run(period: bulk.Period) -> bulk.Result | None:
            try:
                return bulk.ingest_month(settings, client, period, force=args.force)
            except Exception:
                logger.exception("%s: failed", period)
                return None

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for period, result in zip(periods, pool.map(run, periods), strict=True):
                if result is None:
                    failed += 1
                    continue
                rows = f"{result.extraction.rows:,} rows" if result.extraction else ""
                logger.info("%s: %s %s", period, result.status, rows)

    return 1 if failed else 0


def _fetch_utm(args: argparse.Namespace) -> int:
    settings = Settings()
    seed = settings.dbt_dir / "seeds" / utm.SEED_NAME
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        months = utm.update_seed(client, seed, args.start_year, args.end_year)
    logger.info("%s: %s months", seed, months)
    return 0


def _build(args: argparse.Namespace) -> int:
    return warehouse.build(Settings(), select=args.select)


def _ticket(settings: Settings) -> str:
    if settings.mp_ticket is None:
        raise SystemExit("MP_TICKET is not set; add it to .env")
    return settings.mp_ticket.get_secret_value()


def _api(settings: Settings, client: httpx.Client, api: str) -> ApiClient:
    budget = Budget(settings.state_dir / QUOTA_NAME, api, settings.mp_daily_request_limit)
    return ApiClient(client, budget)


def _outside_window(planned: int, args: argparse.Namespace) -> bool:
    """Whether a load of `planned` requests has to wait for the night window."""
    if args.ignore_window or planned <= DAYTIME_ALLOWANCE or in_bulk_window(now_utc()):
        return False
    logger.error(
        "%s requests is a bulk load: run it between 22:00 and 07:00 (Chile), "
        "lower --limit to %s or pass --ignore-window",
        planned,
        DAYTIME_ALLOWANCE,
    )
    return True


def _window_guard(planned: int, args: argparse.Namespace) -> Callable[[], bool] | None:
    """What a bulk load asks before each request, so it stops when the window closes."""
    if args.ignore_window or planned <= DAYTIME_ALLOWANCE:
        return None
    return lambda: in_bulk_window(now_utc())


def _log_fetch(source: str, report: FetchReport, api: ApiClient) -> int:
    logger.info(
        "%s: %s fetched (%s not found), %s already stored, %s requested; %s requests left today",
        source,
        report.fetched,
        report.not_found,
        report.already_stored,
        report.requested,
        api.budget.remaining,
    )
    if report.stopped:
        logger.warning("%s: stopped early (%s); run again to continue", source, report.stopped)
    return 0


def _fetch_quotations(args: argparse.Namespace) -> int:
    settings = Settings()
    if args.code:
        codes = args.code
    elif args.buyer_unit:
        codes = baseline.unit_quotation_codes(settings, args.buyer_unit)[: args.limit]
    else:
        codes = fragmentation.case_order_values(
            settings,
            "quotation_code",
            min_score=args.min_score,
            rule_version=args.rule_version,
            limit=args.limit,
            priority=args.priority,
        )
    store = PayloadStore(settings.bronze_dir, compra_agil.DETAIL_SOURCE)
    stored = set() if args.refresh else store.stored_keys()
    pending = [code for code in codes if code not in stored]
    if _outside_window(len(pending), args):
        return 2
    with httpx.Client(timeout=90.0) as client:
        api = _api(settings, client, compra_agil.API)
        report = compra_agil.fetch_details(
            api,
            store,
            _ticket(settings),
            codes,
            refresh=args.refresh,
            keep_going=_window_guard(len(pending), args),
            workers=args.workers,
        )
    return _log_fetch(compra_agil.DETAIL_SOURCE, report, api)


def _fetch_classic(args: argparse.Namespace) -> int:
    settings = Settings()
    kind: classic.Kind = args.kind
    if args.code:
        codes = args.code
    elif kind == "orders":
        codes = fragmentation.case_order_values(
            settings,
            "order_code",
            min_score=args.min_score,
            rule_version=args.rule_version,
            limit=args.limit,
            priority=args.priority,
        )
    else:
        raise SystemExit("tenders need explicit --code values")
    store = PayloadStore(settings.bronze_dir, classic.SOURCES[kind])
    stored = set() if args.refresh else store.stored_keys()
    pending = [code for code in codes if code not in stored]
    if _outside_window(len(pending), args):
        return 2
    with httpx.Client(timeout=90.0) as client:
        api = _api(settings, client, classic.API)
        report = classic.fetch_details(
            api,
            store,
            _ticket(settings),
            kind,
            codes,
            refresh=args.refresh,
            keep_going=_window_guard(len(pending), args),
        )
    return _log_fetch(classic.SOURCES[kind], report, api)


def _sync_compra_agil(args: argparse.Namespace) -> int:
    settings = Settings()
    cursor_path = settings.state_dir / compra_agil.CURSOR_NAME
    until = datetime.fromisoformat(args.until) if args.until else now_utc()
    since = (
        datetime.fromisoformat(args.since)
        if args.since
        else compra_agil.read_cursor(cursor_path) or until - timedelta(days=1)
    )
    # Roughly three pages per ten-minute window on a working day.
    planned = int((until - since) / compra_agil.MAX_WINDOW) * 3
    if _outside_window(planned, args):
        return 2
    store = PayloadStore(settings.bronze_dir, compra_agil.CHANGES_SOURCE)
    with httpx.Client(timeout=90.0) as client:
        api = _api(settings, client, compra_agil.API)
        report = compra_agil.sync_changes(
            api, store, _ticket(settings), cursor_path, since=since, until=until
        )
    logger.info(
        "%s: %s windows, %s pages, read up to %s; %s requests left today",
        compra_agil.CHANGES_SOURCE,
        report.windows,
        report.pages,
        report.reached.isoformat(),
        api.budget.remaining,
    )
    if report.stopped:
        logger.warning("stopped early (%s); run again to continue", report.stopped)
    return 0


def _detect(args: argparse.Namespace) -> int:
    settings = Settings()
    for summary in [*fragmentation.detect_all(settings), *annual.detect_all(settings)]:
        logger.info("%s: %s cases, %s orders", summary.rule, f"{summary.cases:,}", summary.orders)
    return _classify(args)


def _classify(args: argparse.Namespace) -> int:
    settings = Settings()
    logger.info("%s", classification.classify(settings))
    for version, levels in sorted(classification.counts(settings).items()):
        logger.info("v%s: %s", version, ", ".join(f"{k} {v:,}" for k, v in sorted(levels.items())))
    return 0


def _detect_collusion(args: argparse.Namespace) -> int:
    settings = Settings()
    summary = collusion.detect(settings, collusion.load_screens(settings.rules_dir))
    logger.info(
        "%s: %s quotations and %s suppliers in the baseline",
        summary.screens,
        f"{summary.quotations:,}",
        f"{summary.suppliers:,}",
    )
    for name, rows in summary.rows.items():
        logger.info("%s: %s rows", name, f"{rows:,}")
    return 0


def _dossier(args: argparse.Namespace) -> int:
    settings = Settings()
    case_ids = args.case or dossiers.top_case_ids(settings, args.top)
    for path in dossiers.write(settings, load_rules(settings.rules_dir), case_ids):
        logger.info("%s", path)
    return 0


def _report_cases(args: argparse.Namespace) -> int:
    settings = Settings()
    path = case_report.write(
        settings,
        load_rules(settings.rules_dir),
        args.output,
        min_score=args.min_score,
        rule_version=args.rule_version,
        detailed=args.detailed,
    )
    logger.info("%s", path)
    return 0


def _report_annual(args: argparse.Namespace) -> int:
    settings = Settings()
    rules = load_annual_rules(settings.rules_dir / annual.RULES_DIR)
    logger.info("%s", annual_report.write(settings, rules, args.output))
    return 0


def _report_bunching(args: argparse.Namespace) -> int:
    settings = Settings()
    rules = load_rules(settings.rules_dir)
    logger.info("%s", bunching_report.write(settings, rules, args.output))
    for path in bunching_report.write_charts(settings, rules, args.charts):
        logger.info("%s", path)
    return 0


def _review_sample(args: argparse.Namespace) -> int:
    priority = args.design == "prioridad"
    output = args.output or (review.PRIORITY_SAMPLE_PATH if priority else review.SAMPLE_PATH)
    size = args.size or (review.PRIORITY_PER_STRATUM if priority else review.PER_STRATUM)
    path = review.write_sample(Settings(), output, design=args.design, size=size)
    logger.info("%s", path)
    return 0


def _review_score(args: argparse.Namespace) -> int:
    settings = Settings()
    text = review.render_score(
        review.score(args.sample),
        review.signals(settings, args.sample),
        args.sample,
        review.levels(settings, args.sample),
    )
    args.output.write_text(text, encoding="utf-8")
    logger.info("%s", args.output)
    return 0


def _graph_build(args: argparse.Namespace) -> int:
    settings = Settings()
    tables = graph_extract.extract(settings, min_score=args.min_score)
    with graph_load.connect(settings) as driver:
        graph_load.load(driver, tables)
        summary = graph_analytics.run(driver, settings.graph_dir)
    logger.info("%s: %s", settings.graph_dir, summary)
    return 0


def _terminate(signum: int, frame: object) -> None:
    raise SystemExit(143)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cpi")
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser(
        "ingest-bulk", help="Download monthly purchase-order files into bronze."
    )
    ingest.add_argument("--start", required=True, metavar="YYYY-MM")
    ingest.add_argument("--end", required=True, metavar="YYYY-MM")
    ingest.add_argument("--workers", type=int, default=3)
    ingest.add_argument("--force", action="store_true", help="Re-download unchanged months.")
    ingest.set_defaults(handler=_ingest_bulk)

    fetch_utm = commands.add_parser(
        "fetch-utm", help="Update the versioned monthly UTM series used by dbt."
    )
    fetch_utm.add_argument("--start-year", type=int, default=2018)
    fetch_utm.add_argument("--end-year", type=int, default=date.today().year)
    fetch_utm.set_defaults(handler=_fetch_utm)

    build = commands.add_parser("build", help="Build silver and gold from bronze and test them.")
    build.add_argument("--select", nargs="+", metavar="MODEL", help="dbt node selection.")
    build.set_defaults(handler=_build)

    detect = commands.add_parser("detect", help="Run the versioned rules over gold.")
    detect.set_defaults(handler=_detect)

    classify = commands.add_parser(
        "classify",
        help="Classify the main-rule cases (rerun after fetching quotations).",
    )
    classify.set_defaults(handler=_classify)

    detect_collusion = commands.add_parser(
        "detect-collusion", help="Run the collusion screens over the baseline quotations."
    )
    detect_collusion.set_defaults(handler=_detect_collusion)

    dossier = commands.add_parser("dossier", help="Write the dossier of detected cases.")
    which = dossier.add_mutually_exclusive_group(required=True)
    which.add_argument("--case", nargs="+", metavar="CASE_ID")
    which.add_argument("--top", type=int, metavar="N", help="The N highest-scoring cases.")
    dossier.set_defaults(handler=_dossier)

    report = commands.add_parser(
        "report-cases", help="Write the report of the strongest purchase-splitting cases."
    )
    report.add_argument("--min-score", type=float, default=0.6)
    report.add_argument("--rule-version", type=int, default=2)
    report.add_argument("--detailed", type=int, default=12, help="Cases described in full.")
    report.add_argument("--output", type=Path, default=Path("docs/informes/casos-fragmentacion.md"))
    report.set_defaults(handler=_report_cases)

    annual_parser = commands.add_parser(
        "report-annual",
        help="Write the report of Compra Ágil purchases of one rubro over a year.",
    )
    annual_parser.add_argument(
        "--output", type=Path, default=Path("docs/informes/compra-agil-anual.md")
    )
    annual_parser.set_defaults(handler=_report_annual)

    bunching = commands.add_parser(
        "report-bunching", help="Write the report of orders piling up just under the cap."
    )
    bunching.add_argument("--output", type=Path, default=Path("docs/informes/tope-compra-agil.md"))
    bunching.add_argument(
        "--charts", type=Path, default=Path("docs/img"), help="Folder for the SVG charts."
    )
    bunching.set_defaults(handler=_report_bunching)

    sample = commands.add_parser(
        "review-sample", help="Write a stratified sample of cases for manual review."
    )
    sample.add_argument("--design", choices=review.DESIGNS, default="estratos")
    sample.add_argument("--size", type=int, help="Cases per stratum.")
    sample.add_argument("--output", type=Path, help="Default depends on --design.")
    sample.set_defaults(handler=_review_sample)

    scored = commands.add_parser(
        "review-score", help="Summarise the manual review: precision per stratum."
    )
    scored.add_argument("--sample", type=Path, default=review.SAMPLE_PATH)
    scored.add_argument("--output", type=Path, default=review.RESULT_PATH)
    scored.set_defaults(handler=_review_score)

    graph = commands.add_parser(
        "graph-build", help="Rebuild the Neo4j graph from gold and write its analytics."
    )
    graph.add_argument("--min-score", type=float, default=0.6, help="Cases to include.")
    graph.set_defaults(handler=_graph_build)

    def add_fetch_options(command: argparse.ArgumentParser) -> None:
        command.add_argument("--code", nargs="+", help="Explicit codes instead of case orders.")
        command.add_argument("--min-score", type=float, default=0.6, help="Cases to cover.")
        command.add_argument(
            "--priority",
            action="store_true",
            help="Cover priority cases (identical orders at the cap), whatever their score.",
        )
        command.add_argument("--rule-version", type=int, help="Only cases of this version.")
        command.add_argument("--limit", type=int, help="At most this many codes.")
        command.add_argument("--refresh", action="store_true", help="Fetch stored codes again.")
        command.add_argument("--ignore-window", action="store_true")

    quotations = commands.add_parser(
        "fetch-quotations", help="Fetch Compra Ágil quotation details for detected cases."
    )
    add_fetch_options(quotations)
    quotations.add_argument(
        "--buyer-unit",
        nargs="+",
        metavar="CODE",
        help="Every quotation of these buyer units (the baseline) instead of case orders.",
    )
    quotations.add_argument("--workers", type=int, default=1, help="Simultaneous requests.")
    quotations.set_defaults(handler=_fetch_quotations)

    classic_api = commands.add_parser(
        "fetch-classic", help="Fetch order or tender details from the classic API."
    )
    classic_api.add_argument("kind", choices=sorted(classic.ENDPOINTS))
    add_fetch_options(classic_api)
    classic_api.set_defaults(handler=_fetch_classic)

    sync = commands.add_parser(
        "sync-compra-agil", help="Read the stream of changed Compra Ágil processes."
    )
    sync.add_argument("--since", metavar="ISO", help="Default: where the last run stopped.")
    sync.add_argument("--until", metavar="ISO", help="Default: now.")
    sync.add_argument("--ignore-window", action="store_true")
    sync.set_defaults(handler=_sync_compra_agil)

    args = parser.parse_args(argv)
    # A load stopped with SIGTERM still writes what it has fetched. Background jobs
    # started from a script ignore SIGINT, so this is the only clean way to stop them.
    signal.signal(signal.SIGTERM, _terminate)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("neo4j").setLevel(logging.WARNING)
    handler = args.handler
    return int(handler(args))
