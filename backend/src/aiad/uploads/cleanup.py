"""Delete unconfirmed upload originals after 7 days (OQ-33, REQ-046).

A daily job per tenant removes the file and sets `file_deleted_at`. The row stays as a record.
The confirmed path (original deleted after the mapping) belongs to AIAD-197.
"""

from collections.abc import Awaitable, Callable

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.queue import Job, enqueue
from aiad.tenancy.worker import run_job
from aiad.uploads.storage import stored_path

KIND = "uploads.cleanup"
RETENTION_DAYS = 7
logger = structlog.get_logger()

_TENANTS = text("SELECT app.worker_tenants()")
_EXPIRED = text(
    "SELECT id, storage_name FROM app.upload WHERE file_deleted_at IS NULL"
    " AND status IN ('received', 'mapping_proposed')"
    " AND created_at < now() - make_interval(days => :days) ORDER BY created_at"
)
_MARK = text("UPDATE app.upload SET file_deleted_at = now() WHERE id = :id")


async def purge_expired(session: AsyncSession, tenant_id: str, upload_dir: str) -> int:
    """Remove the expired originals of the session's tenant; returns how many."""
    rows = (await session.execute(_EXPIRED, {"days": RETENTION_DAYS})).all()
    for row in rows:
        stored_path(upload_dir, tenant_id, row.storage_name).unlink(missing_ok=True)
        await session.execute(_MARK, {"id": row.id})
    return len(rows)


def make_cleanup_handler(upload_dir: str) -> Callable[[AsyncSession, Job], Awaitable[None]]:
    async def handle_cleanup(session: AsyncSession, job: Job) -> None:
        removed = await purge_expired(session, job.tenant_id, upload_dir)
        logger.info("uploads.cleanup", tenant_id=job.tenant_id, removed=removed)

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
