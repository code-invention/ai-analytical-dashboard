"""24-month backfill on the low lane with a checkpoint after every page (REQ-007, REQ-012).

A page is written and its cursor saved in one transaction. A crash leaves the last committed
page and its cursor, so the next claim resumes at the following page; the raw upsert is
idempotent, so a replayed page creates no duplicate. The connector decides the 24-month window.
"""

import json
from collections import defaultdict
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.dashboards.seed_job import KIND as SEED_DASHBOARDS
from aiad.dashboards.seed_job import queue_app_seed_once
from aiad.sync.connector_config import source_paused
from aiad.sync.contract import Connector, RawRecord
from aiad.sync.hooks import HOOKS, SourceHooks, close_run
from aiad.sync.queue import Job, enqueue
from aiad.sync.raw_writer import write_raw
from aiad.sync.runs import record_run
from aiad.sync.worker import Handler
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
BACKFILL = "sync.backfill"
TIMEZONE = ZoneInfo("Europe/Berlin")

# Opens the connector of one (tenant, source) with its credentials and budget.
OpenConnector = Callable[[str, str], AbstractAsyncContextManager[Connector]]
Window = tuple[time, time]

_ENSURE_CONNECTOR = text(
    "INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s) ON CONFLICT DO NOTHING"
)
_READ_CURSOR = text(
    "SELECT cursor_value FROM app.sync_cursor"
    " WHERE tenant_id = :t AND source = :s AND job_type = 'backfill'"
)
_SAVE_CURSOR = text(
    "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
    " VALUES (:t, :s, 'backfill', CAST(:v AS jsonb))"
    " ON CONFLICT (tenant_id, source, job_type)"
    " DO UPDATE SET cursor_value = excluded.cursor_value, updated_at = now()"
)
_CLEAR_CURSOR = text(
    "DELETE FROM app.sync_cursor WHERE tenant_id = :t AND source = :s AND job_type = 'backfill'"
)
# A killed worker never closes its run row; the new claim is the only backfill for the source.
_CLOSE_ORPHANS = text(
    "UPDATE app.sync_run SET status = 'failed', error = 'Interrupted', ended_at = now()"
    " WHERE tenant_id = :t AND source = :s AND job_type = 'backfill' AND status = 'running'"
)


def parse_quiet_hours(value: str) -> Window:
    """Parse "08:00-18:00": the business hours a backfill avoids."""
    start, _, end = value.partition("-")
    window = (time.fromisoformat(start), time.fromisoformat(end))
    if window[0] >= window[1]:
        raise ValueError("BACKFILL_QUIET_HOURS must end after it starts")
    return window


def preferred_start(now: datetime, window: Window) -> datetime | None:
    """The end of the business-hours window when `now` is inside it, else None (run now)."""
    local = now.astimezone(TIMEZONE)
    if window[0] <= local.time() < window[1]:
        return datetime.combine(local.date(), window[1], TIMEZONE)
    return None


# One backfill start per (tenant, source) at a time: a normal queue and a start-now cannot
# interleave. A run that ends during the checks is caught by the re-check before the enqueue.
_LOCK = text("SELECT pg_advisory_xact_lock(hashtext(:k))")


async def _lock_start(session: AsyncSession, tenant_id: str, source: str) -> None:
    await session.execute(_LOCK, {"k": f"backfill-start:{tenant_id}:{source}"})


async def queue_backfill(
    session: AsyncSession, tenant_id: str, source: str, now: datetime, window: Window
) -> bool:
    """Queue a low-lane backfill after business hours; False when one is already open.

    The cursor table references the connector row, so the row is created here if missing.
    """
    await _lock_start(session, tenant_id, source)
    await session.execute(_ENSURE_CONNECTOR, {"t": tenant_id, "s": source})
    return await enqueue(
        session,
        tenant_id,
        BACKFILL,
        "low",
        payload={"source": source},
        dedupe_key=f"backfill:{source}",
        run_after=preferred_start(now, window),
    )


_FIRST_IMPORT_DONE = text(
    "SELECT 1 FROM app.sync_run WHERE tenant_id = :t AND source = :s"
    " AND job_type = 'backfill' AND status = 'success' LIMIT 1"
)
# A waiting job keeps its row, so "Finish" then "Start now" still leaves one job.
_MOVE_WAITING = text(
    "UPDATE app.job SET run_after = now() WHERE tenant_id = :t AND kind = :kind"
    " AND dedupe_key = :key AND status = 'queued' RETURNING id"
)
_RUNNING = text(
    "SELECT 1 FROM app.job WHERE tenant_id = :t AND kind = :kind AND dedupe_key = :key"
    " AND status = 'running' LIMIT 1"
)


async def first_import_done(session: AsyncSession, tenant_id: str, source: str) -> bool:
    done = await session.execute(_FIRST_IMPORT_DONE, {"t": tenant_id, "s": source})
    return done.first() is not None


StartNow = Literal["queued", "moved", "exists", "not_first_import", "running"]


async def start_backfill_now(session: AsyncSession, tenant_id: str, source: str) -> StartNow:
    """Run the first backfill of a source at once, inside business hours too (REQ-092).

    Queues the low-lane job with `run_after = now()` (database time), or moves a waiting job
    to now. A source with a successful backfill is not a first import, and a running backfill
    cannot start again.
    """
    key = {"t": tenant_id, "kind": BACKFILL, "key": f"backfill:{source}"}
    done = {"t": tenant_id, "s": source}
    await _lock_start(session, tenant_id, source)
    if (await session.execute(_FIRST_IMPORT_DONE, done)).first():
        return "not_first_import"
    if (await session.execute(_MOVE_WAITING, key)).first():
        return "moved"
    if (await session.execute(_RUNNING, key)).first():
        return "running"
    # A run that finished after the first check leaves no running job: look again.
    if (await session.execute(_FIRST_IMPORT_DONE, done)).first():
        return "not_first_import"
    await session.execute(_ENSURE_CONNECTOR, {"t": tenant_id, "s": source})
    created = await enqueue(
        session,
        tenant_id,
        BACKFILL,
        "low",
        payload={"source": source},
        dedupe_key=f"backfill:{source}",
    )
    if created:
        return "queued"
    # An open job appeared anyway: make sure a waiting one starts now.
    if (await session.execute(_MOVE_WAITING, key)).first():
        return "moved"
    return "exists"


async def run_backfill(
    engine: AsyncEngine, tenant_id: str, source: str, open_connector: OpenConnector
) -> None:
    key = {"t": tenant_id, "s": source}

    async def start(session: AsyncSession) -> str | None:
        await session.execute(_CLOSE_ORPHANS, key)
        value = (await session.execute(_READ_CURSOR, key)).scalar_one_or_none()
        return value if isinstance(value, str) else None

    cursor = await run_job(engine, tenant_id, start)
    hooks = HOOKS.get(source, SourceHooks())
    finished = False
    # The connector opens inside the run row, so a setup failure is recorded as a failed run.
    async with (
        record_run(engine, tenant_id, source, "backfill") as counts,
        open_connector(tenant_id, source) as connector,
    ):
        description = connector.describe()
        async for page in connector.backfill(cursor):
            by_entity: dict[str, list[RawRecord]] = defaultdict(list)
            for record in page.records:
                by_entity[record.entity].append(record)

            async def checkpoint(
                session: AsyncSession,
                groups: dict[str, list[RawRecord]] = by_entity,
                after: str | None = page.next_cursor,
                page_records: Sequence[RawRecord] = page.records,
            ) -> None:
                for entity, records in groups.items():
                    result = await write_raw(session, tenant_id, description, records)
                    counts.add(result, len(records), entity)
                if hooks.after_page is not None:
                    await hooks.after_page(session, tenant_id, page_records)
                if after is None:
                    await close_run(session, tenant_id, source, _CLEAR_CURSOR)
                else:
                    await session.execute(_SAVE_CURSOR, {**key, "v": json.dumps(after)})

            await run_job(engine, tenant_id, checkpoint)
            finished = finished or page.next_cursor is None

        # The connector ended without a final page (for example, its areas are now off):
        # the cursor is stale, so clear it and run the run-end steps once.
        if not finished:

            async def close(session: AsyncSession) -> None:
                await close_run(session, tenant_id, source, _CLEAR_CURSOR)

            await run_job(engine, tenant_id, close)

    # The run row is closed as success when the block above ends without an error.
    async def queue_seed(session: AsyncSession) -> None:
        await enqueue(session, tenant_id, SEED_DASHBOARDS, "low", dedupe_key=SEED_DASHBOARDS)
        await queue_app_seed_once(session, tenant_id, source)

    # A failure here must not rerun the whole backfill; the Admin retry endpoint recovers.
    try:
        await run_job(engine, tenant_id, queue_seed)
    except Exception as error:
        logger.error(
            "dashboards_seed_enqueue_failed",
            tenant_id=tenant_id,
            error_type=type(error).__name__,
        )


def make_backfill_handler(engine: AsyncEngine, open_connector: OpenConnector) -> Handler:
    """The `sync.backfill` handler. It runs its own short transactions per page, so the job
    session the worker passes is not used: one transaction around a whole backfill would
    commit nothing until the end."""

    async def handle(_: AsyncSession, job: Job) -> None:
        source = str(job.payload["source"])
        # A job queued before a pause ends here, before any source request (REQ-095).
        if await run_job(engine, job.tenant_id, lambda s: source_paused(s, source)):
            return
        await run_backfill(engine, job.tenant_id, source, open_connector)

    return handle
