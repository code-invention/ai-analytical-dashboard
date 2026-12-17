"""Worker container entry point: `python -m aiad.worker` (deploy/compose.yaml)."""

import asyncio
import contextlib
import signal
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.agent.resume import KIND as AGENT_RESUME
from aiad.agent.resume import make_resume_handler
from aiad.ai_provider import build_provider
from aiad.audit.retention import RETENTION_JOB, run_retention
from aiad.config import Settings, get_settings
from aiad.dashboards.seed_job import KIND as SEED_DASHBOARDS
from aiad.dashboards.seed_job import handle_seed
from aiad.knowledge.index_job import KIND as INDEX_UPDATE
from aiad.knowledge.index_job import OpenFetcher, PageFetcher, make_index_handler
from aiad.logging import configure_logging
from aiad.metrics.refresh import handle_refresh
from aiad.model.link_suggestions import KIND as LINK_SUGGEST
from aiad.model.link_suggestions import make_link_handler
from aiad.model.people_matching import handle_people_match
from aiad.sync.alerts import alert_config, configure_alerts
from aiad.sync.backfill import BACKFILL, OpenConnector, make_backfill_handler
from aiad.sync.factories import make_open_connector
from aiad.sync.incremental import make_incremental_handler
from aiad.sync.jira_accounts import KIND as JIRA_REPORT
from aiad.sync.jira_accounts import (
    TICK_HOURS,
    TICK_JITTER_SECONDS,
    enqueue_reports,
    make_report_handler,
)
from aiad.sync.reconcile import make_reconcile_handler
from aiad.sync.scheduler import INCREMENTAL, RECONCILE, TIMEZONE, build_scheduler, build_schedules
from aiad.sync.webhook_fetch import KIND as WEBHOOK_FETCH
from aiad.sync.webhook_fetch import handle_fetch
from aiad.sync.worker import Handler, Registry, run_worker
from aiad.tenancy.worker import create_worker_engine
from aiad.uploads.cleanup import KIND as UPLOAD_CLEANUP
from aiad.uploads.cleanup import enqueue_cleanup, make_cleanup_handler

POLL_INTERVAL_SECONDS = 5.0
LEASE = timedelta(minutes=15)


def make_open_fetcher(open_connector: OpenConnector) -> OpenFetcher:
    """The tenant's TeamOS connector reads the page text; its live lookup applies the exclusions."""

    @asynccontextmanager
    async def open_fetcher(tenant_id: str) -> AsyncIterator[PageFetcher]:
        async with open_connector(tenant_id, "notion") as connector:

            async def fetch(page_id: str) -> Mapping[str, Any]:
                return await connector.live_lookup("page", page_id)

            yield fetch

    return open_fetcher


def build_registry(
    engine: AsyncEngine, settings: Settings, app_engine: AsyncEngine | None = None
) -> Registry:
    """Job handlers by kind; the connector handlers need the engine and the settings.

    Only the agent resume handler gets `app_engine` (role aiad_app); without it the handler is
    not registered (ADR-003, Amendment 2026-12-04).

    The AI provider is built here, so invalid AI settings stop the worker at start-up.
    """
    open_connector = make_open_connector(engine, settings)
    open_fetcher = make_open_fetcher(open_connector)
    # The reason text of a link suggestion comes from the small model (ADR-005).
    small = settings.model_copy(update={"ai_chat_model": settings.ai_small_model})
    registry: dict[str, Handler] = {
        INDEX_UPDATE: make_index_handler(build_provider(settings), open_fetcher),
        LINK_SUGGEST: make_link_handler(build_provider(small)),
        "aggregate.refresh": handle_refresh,
        "people.match": handle_people_match,
        SEED_DASHBOARDS: handle_seed,
        UPLOAD_CLEANUP: make_cleanup_handler(settings.upload_dir),
        WEBHOOK_FETCH: handle_fetch,
        JIRA_REPORT: make_report_handler(engine, settings),
        BACKFILL: make_backfill_handler(engine, open_connector),
        INCREMENTAL: make_incremental_handler(engine, open_connector),
        RECONCILE: make_reconcile_handler(
            engine, open_connector, settings.reconcile_max_delete_percent
        ),
    }
    if app_engine is not None:
        registry[AGENT_RESUME] = make_resume_handler(app_engine, settings)
    return registry


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    configure_alerts(alert_config(settings))
    engine = create_worker_engine(settings)
    # Role aiad_app, only for the agent resume handler (ADR-003, Amendment 2026-12-04).
    app_engine = create_async_engine(
        settings.database_url(), pool_size=settings.database_pool_size, pool_pre_ping=True
    )
    registry = build_registry(engine, settings, app_engine=app_engine)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Windows has no loop signal handlers; the container runs Linux.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop.set)
    scheduler = build_scheduler(
        engine, registry, build_schedules(settings.sync_poll_interval_minutes)
    )
    scheduler.add_job(
        enqueue_cleanup,
        CronTrigger(hour=3, minute=0, timezone=TIMEZONE),
        args=(engine,),
        id=UPLOAD_CLEANUP,
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        run_retention,
        CronTrigger(hour=3, minute=30, timezone=TIMEZONE),
        args=(engine, settings.audit_retention_days, settings.chat_retention_days),
        id=RETENTION_JOB,
        coalesce=True,
        # A restart or a busy loop at 03:30 must not skip the day: entries would pass 365 days.
        misfire_grace_time=3600,
        max_instances=1,
    )
    scheduler.add_job(
        enqueue_reports,
        IntervalTrigger(hours=TICK_HOURS, jitter=TICK_JITTER_SECONDS, timezone=TIMEZONE),
        args=(engine,),
        id=JIRA_REPORT,
        coalesce=True,
        misfire_grace_time=3600,
        max_instances=1,
    )
    scheduler.start()
    try:
        await run_worker(
            engine,
            registry,
            concurrency=settings.worker_concurrency,
            poll_interval=POLL_INTERVAL_SECONDS,
            lease=LEASE,
            stop=stop,
        )
    finally:
        scheduler.shutdown(wait=False)
        await app_engine.dispose()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
