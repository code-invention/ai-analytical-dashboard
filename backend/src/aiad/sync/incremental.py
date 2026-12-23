"""Hourly incremental sync (REQ-008, REQ-075, REQ-015).

Each page is written and its cursor saved in one transaction, as in a backfill. A failed run
leaves its last committed page cursor and a 'failed' run row, so the next run resumes at that
page and the sync status shows the failure. A finished run clears the cursor. The next run
reads changes since the first start in the chain of runs that led to the last success
(backfill or incremental) minus a safety margin; a failed run after that success does not move
the mark, so its gap is read next time. With no successful run, `since` is None and the
connector uses its default window.
"""

import json
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.dashboards.seed_job import queue_app_seed_once, queue_seed_once
from aiad.sync.backfill import OpenConnector
from aiad.sync.connector_config import source_paused
from aiad.sync.contract import RawRecord
from aiad.sync.hooks import HOOKS, SourceHooks, close_run
from aiad.sync.queue import Job
from aiad.sync.raw_writer import write_raw
from aiad.sync.runs import record_run
from aiad.sync.worker import Handler
from aiad.tenancy.worker import run_job

_READ_CURSOR = text(
    "SELECT cursor_value FROM app.sync_cursor"
    " WHERE tenant_id = :t AND source = :s AND job_type = 'incremental'"
)
_SAVE_CURSOR = text(
    "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
    " VALUES (:t, :s, 'incremental', CAST(:v AS jsonb))"
    " ON CONFLICT (tenant_id, source, job_type)"
    " DO UPDATE SET cursor_value = excluded.cursor_value, updated_at = now()"
)
_CLEAR_CURSOR = text(
    "DELETE FROM app.sync_cursor WHERE tenant_id = :t AND source = :s AND job_type = 'incremental'"
)
logger = structlog.get_logger()
# Covers clock skew with the source and records that change while a page is read.
SYNC_SINCE_SAFETY_MARGIN = timedelta(minutes=10)
# started_at, not ended_at: a record may change after the run read it. The latest success S
# may have resumed from the cursor of failed runs before it, whose earlier pages S did not read.
# So the mark is the first start in the chain of runs of S's job type after the previous success.
_HIGH_WATER_MARK = text(
    "WITH s AS ("
    " SELECT job_type, started_at FROM app.sync_run"
    " WHERE tenant_id = :t AND source = :s AND status = 'success'"
    " AND job_type IN ('backfill', 'incremental') ORDER BY started_at DESC LIMIT 1)"
    " SELECT min(r.started_at) FROM app.sync_run r, s"
    " WHERE r.tenant_id = :t AND r.source = :s AND r.job_type = s.job_type"
    " AND r.started_at <= s.started_at"
    " AND r.started_at > coalesce((SELECT max(p.started_at) FROM app.sync_run p"
    " WHERE p.tenant_id = :t AND p.source = :s AND p.job_type = s.job_type"
    " AND p.status = 'success' AND p.started_at < s.started_at), '-infinity'::timestamptz)"
)
# A killed worker never closes its run row; the new claim is the only incremental for the source.
_CLOSE_ORPHANS = text(
    "UPDATE app.sync_run SET status = 'failed', error = 'Interrupted', ended_at = now()"
    " WHERE tenant_id = :t AND source = :s AND job_type = 'incremental' AND status = 'running'"
)


async def run_incremental(
    engine: AsyncEngine, tenant_id: str, source: str, open_connector: OpenConnector
) -> None:
    key = {"t": tenant_id, "s": source}

    async def start(session: AsyncSession) -> tuple[str | None, datetime | None]:
        await session.execute(_CLOSE_ORPHANS, key)
        value = (await session.execute(_READ_CURSOR, key)).scalar_one_or_none()
        mark = (await session.execute(_HIGH_WATER_MARK, key)).scalar_one_or_none()
        since = mark.astimezone(UTC) - SYNC_SINCE_SAFETY_MARGIN if mark else None
        return (value if isinstance(value, str) else None), since

    cursor, since = await run_job(engine, tenant_id, start)
    hooks = HOOKS.get(source, SourceHooks())
    finished = False
    # The connector opens inside the run row, so a setup failure is recorded as a failed run.
    async with (
        record_run(engine, tenant_id, source, "incremental") as counts,
        open_connector(tenant_id, source) as connector,
    ):
        description = connector.describe()
        async for page in connector.incremental(cursor, since):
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
        await queue_seed_once(session, tenant_id)
        await queue_app_seed_once(session, tenant_id, source)

    # A failure here must not fail the sync; the Admin retry endpoint recovers.
    try:
        await run_job(engine, tenant_id, queue_seed)
    except Exception as error:
        logger.error(
            "dashboards_seed_enqueue_failed",
            tenant_id=tenant_id,
            error_type=type(error).__name__,
        )


def make_incremental_handler(engine: AsyncEngine, open_connector: OpenConnector) -> Handler:
    """The `sync.incremental` handler; like the backfill it commits per page, so the job
    session the worker passes is not used."""

    async def handle(_: AsyncSession, job: Job) -> None:
        source = str(job.payload["source"])
        # A job queued before a pause ends here, before any source request (REQ-095).
        if await run_job(engine, job.tenant_id, lambda s: source_paused(s, source)):
            return
        await run_incremental(engine, job.tenant_id, source, open_connector)

    return handle
