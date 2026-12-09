"""The `dashboards.seed` job: create the standard dashboards after a successful import (REQ-094)."""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.dashboards.prebuilt import ensure_prebuilt_dashboards
from aiad.sync.queue import Job, enqueue

KIND = "dashboards.seed"
logger = structlog.get_logger()

_HAS_SEED_JOB = text(
    "SELECT EXISTS (SELECT 1 FROM app.job WHERE tenant_id = :tenant_id AND kind = :kind)"
)


async def handle_seed(session: AsyncSession, job: Job) -> None:
    created = await ensure_prebuilt_dashboards(session)
    logger.info("dashboards.seed", tenant_id=job.tenant_id, created=len(created))


async def queue_seed_once(session: AsyncSession, tenant_id: str) -> bool:
    """Queue the seed job unless the tenant has a `dashboards.seed` job in any state.

    A tenant that imported before the seed existed gets its standard dashboards after its next
    incremental sync; a tenant whose Admin deleted a dashboard does not get it back on each sync.

    Dependency: the rule reads the `dashboards.seed` rows in `app.job`, as does the notice state
    in `admin/prebuilt_dashboards.py`. A job-retention purge must keep these rows, or first add
    a durable marker for both. The filter on `tenant_id` is explicit: row-level security does not
    scope the reads of the worker role on `app.job`.
    """
    seen = (await session.execute(_HAS_SEED_JOB, {"tenant_id": tenant_id, "kind": KIND})).scalar()
    if seen:
        return False
    return await enqueue(session, tenant_id, KIND, "low", dedupe_key=KIND)
