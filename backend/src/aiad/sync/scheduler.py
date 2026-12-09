"""APScheduler enqueues jobs and nothing else (ADR-007); workers run them.

A kind is scheduled only when the registry has a handler for it, so an unfinished
connector never fills the queue with jobs that cannot run.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.base import BaseTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.outbox import ROUTES, Route, dispatch
from aiad.sync.queue import Lane, enqueue
from aiad.sync.worker import Registry
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
TIMEZONE = "Europe/Berlin"
INCREMENTAL = "sync.incremental"
RECONCILE = "sync.reconcile"
OUTBOX_DISPATCH = "outbox.dispatch"
OUTBOX_INTERVAL_SECONDS = 10

_TENANTS = text("SELECT app.worker_tenants()")
# A paused source queues nothing (REQ-095); `enabled` stays, so its data stays visible.
_CONNECTORS = text(
    "SELECT source FROM app.connector WHERE enabled"
    " AND COALESCE(config ->> 'paused', 'false') <> 'true' ORDER BY source"
)
# Incremental runs start only after the backfill ended: a successful run and no resume cursor.
_BACKFILLED = text(
    "SELECT c.source FROM app.connector c WHERE c.enabled"
    " AND COALESCE(c.config ->> 'paused', 'false') <> 'true'"
    " AND EXISTS (SELECT 1 FROM app.sync_run r WHERE r.tenant_id = c.tenant_id"
    " AND r.source = c.source AND r.job_type = 'backfill' AND r.status = 'success')"
    " AND NOT EXISTS (SELECT 1 FROM app.sync_cursor k WHERE k.tenant_id = c.tenant_id"
    " AND k.source = c.source AND k.job_type = 'backfill')"
    " ORDER BY c.source"
)


@dataclass(frozen=True)
class Schedule:
    kind: str
    lane: Lane
    trigger: BaseTrigger
    job_type: Literal["incremental", "reconcile"]
    # An interval trigger first fires one interval after start; a restart must not delay the poll.
    fire_at_start: bool = False


def build_schedules(poll_interval_minutes: int = 60) -> tuple[Schedule, ...]:
    """The incremental poll runs every `poll_interval_minutes` (SYNC_POLL_INTERVAL_MINUTES)."""
    return (
        Schedule(
            INCREMENTAL,
            "high",
            IntervalTrigger(minutes=poll_interval_minutes, timezone=TIMEZONE),
            "incremental",
            fire_at_start=True,
        ),
        Schedule(RECONCILE, "high", CronTrigger(hour=2, minute=0, timezone=TIMEZONE), "reconcile"),
    )


SCHEDULES = build_schedules()


async def enqueue_due(engine: AsyncEngine, schedule: Schedule) -> int:
    """Enqueue one job per enabled connector of every tenant; returns how many were new.

    The enabled connector is the gate (an incremental job also needs a finished backfill); tenant
    status is not filtered (Tech Lead decision 2026-11-25, REQ-085). One failing tenant is
    logged and the others still run.
    """
    async with engine.connect() as conn:
        tenants = [row[0] for row in await conn.execute(_TENANTS)]
    created = 0
    for tenant in tenants:

        async def job(session: AsyncSession, tenant: str = tenant) -> int:
            query = _BACKFILLED if schedule.job_type == "incremental" else _CONNECTORS
            sources = [row[0] for row in await session.execute(query)]
            new = 0
            for source in sources:
                key = f"{schedule.job_type}:{source}"
                new += await enqueue(
                    session,
                    tenant,
                    schedule.kind,
                    schedule.lane,
                    payload={"source": source},
                    dedupe_key=key,
                )
            return new

        try:
            created += await run_job(engine, tenant, job)
        except Exception as error:
            logger.error(
                "schedule_tenant_failed", tenant_id=tenant, error_type=type(error).__name__
            )
    return created


async def _tick(engine: AsyncEngine, schedule: Schedule) -> None:
    # A failed tick must not stop the scheduler; the next tick enqueues again.
    try:
        await enqueue_due(engine, schedule)
    except Exception as error:
        logger.error("schedule_tick_failed", error_type=type(error).__name__)


async def _dispatch_tick(engine: AsyncEngine, routes: Sequence[Route]) -> None:
    try:
        await dispatch(engine, routes)
    except Exception as error:
        logger.error("outbox_tick_failed", error_type=type(error).__name__)


def build_scheduler(
    engine: AsyncEngine, registry: Registry, schedules: Sequence[Schedule] = SCHEDULES
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    for schedule in schedules:
        if schedule.kind in registry:
            scheduler.add_job(
                _tick,
                schedule.trigger,
                args=(engine, schedule),
                id=schedule.kind,
                coalesce=True,
                max_instances=1,
                misfire_grace_time=300,
                **({"next_run_time": datetime.now(UTC)} if schedule.fire_at_start else {}),
            )
    # All routes or none: an event is marked dispatched once, so a missing handler must not
    # drop its job for good. Events wait in the outbox until every route can run.
    if all(route.kind in registry for route in ROUTES):
        scheduler.add_job(
            _dispatch_tick,
            IntervalTrigger(seconds=OUTBOX_INTERVAL_SECONDS),
            args=(engine, ROUTES),
            id=OUTBOX_DISPATCH,
            coalesce=True,
            max_instances=1,
        )
    return scheduler
