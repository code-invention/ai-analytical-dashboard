"""Delete unconfirmed upload originals after 7 days (OQ-33, REQ-046).

A daily job per tenant removes the file and sets `file_deleted_at`. The row stays as a record.
A confirmed upload deletes its file at once (AIAD-197); a `loaded` row that still has a file
(a failed delete) is picked up here at the next run.
"""

import time
from collections.abc import Awaitable, Callable

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.queue import Job, enqueue
from aiad.tenancy.worker import run_job
from aiad.uploads.storage import stored_path, tenant_dir

KIND = "uploads.cleanup"
RETENTION_DAYS = 7
# A .part file is an upload that never finished; the route removes it, this is the safety net.
PART_MAX_AGE_SECONDS = 24 * 60 * 60
logger = structlog.get_logger()

_TENANTS = text("SELECT app.worker_tenants()")
_EXPIRED = text(
    "SELECT id, storage_name FROM app.upload WHERE file_deleted_at IS NULL"
    " AND (status = 'loaded' OR (status IN ('received', 'mapping_proposed')"
    " AND created_at < now() - make_interval(days => :days))) ORDER BY created_at"
)
_MARK = text("UPDATE app.upload SET file_deleted_at = now() WHERE id = :id")


async def purge_expired(session: AsyncSession, tenant_id: str, upload_dir: str) -> int:
    """Remove the expired originals of the session's tenant; returns how many."""
    rows = (await session.execute(_EXPIRED, {"days": RETENTION_DAYS})).all()
    for row in rows:
        stored_path(upload_dir, tenant_id, row.storage_name).unlink(missing_ok=True)
        await session.execute(_MARK, {"id": row.id})
    return len(rows)


def purge_stale_parts(upload_dir: str, tenant_id: str, now: float | None = None) -> int:
    """Remove `*.part` files older than a day from the tenant folder; returns how many."""
    cutoff = (time.time() if now is None else now) - PART_MAX_AGE_SECONDS
    removed = 0
    for path in tenant_dir(upload_dir, tenant_id).glob("*.part"):
        try:
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)
                removed += 1
        except OSError as error:  # one bad file must not stop the rest
            logger.warning("upload_part_cleanup_failed", error_type=type(error).__name__)
    return removed


def make_cleanup_handler(upload_dir: str) -> Callable[[AsyncSession, Job], Awaitable[None]]:
    async def handle_cleanup(session: AsyncSession, job: Job) -> None:
        removed = await purge_expired(session, job.tenant_id, upload_dir)
        parts = purge_stale_parts(upload_dir, job.tenant_id)
        logger.info("uploads.cleanup", tenant_id=job.tenant_id, removed=removed, parts=parts)

    return handle_cleanup


async def enqueue_cleanup(engine: AsyncEngine) -> None:
    """Queue one cleanup job per tenant; a failing tenant is logged and the others still run."""
    try:
        async with engine.connect() as conn:
            tenants = [row[0] for row in await conn.execute(_TENANTS)]
    except Exception as error:
        logger.error("upload_cleanup_tick_failed", error_type=type(error).__name__)
        return
    for tenant in tenants:

        async def job(session: AsyncSession, tenant: str = tenant) -> bool:
            return await enqueue(session, tenant, KIND, "low", dedupe_key=KIND)

        try:
            await run_job(engine, tenant, job)
        except Exception as error:
            logger.error(
                "upload_cleanup_enqueue_failed", tenant_id=tenant, error_type=type(error).__name__
            )
