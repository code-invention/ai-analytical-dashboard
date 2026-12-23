"""The `dashboards.seed` job: create the standard dashboards after a successful import (REQ-094).

The `dashboards.seed_app` job creates the dashboard of one app after the first successful sync
of that app (AIAD-535).
"""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.dashboards.prebuilt import (
    APP_DASHBOARDS,
    ensure_app_dashboard,
    ensure_prebuilt_dashboards,
)
from aiad.sync.queue import Job, enqueue

KIND = "dashboards.seed"
APP_KIND = "dashboards.seed_app"
logger = structlog.get_logger()

_HAS_SEED_JOB = text(
    "SELECT EXISTS (SELECT 1 FROM app.job WHERE tenant_id = :tenant_id AND kind = :kind)"
)
_HAS_APP_SEED_JOB = text(
    "SELECT EXISTS (SELECT 1 FROM app.job WHERE tenant_id = :tenant_id AND kind = :kind"
    " AND dedupe_key = :key)"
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


async def handle_app_seed(session: AsyncSession, job: Job) -> None:
    source = job.payload.get("source")
    if not isinstance(source, str) or source not in APP_DASHBOARDS:
        raise ValueError("the job names no app with a dashboard")
    created = await ensure_app_dashboard(session, source)
    logger.info("dashboards.seed_app", tenant_id=job.tenant_id, source=source, created=created)


async def queue_app_seed_once(session: AsyncSession, tenant_id: str, source: str) -> bool:
    """Queue the job for the dashboard of `source`, once for each tenant and source.

    The rule is the one of `queue_seed_once`, with the same dependency on the rows in `app.job`:
    a `dashboards.seed_app` job of the source in any state stops a second one. So a tenant that
    synced the app before this job existed gets the dashboard after its next sync, and a
    dashboard that an operator removed does not return. A source without a spec file gets no job.
    """
    if source not in APP_DASHBOARDS:
        return False
    key = f"{APP_KIND}:{source}"
    seen = await session.scalar(
        _HAS_APP_SEED_JOB, {"tenant_id": tenant_id, "kind": APP_KIND, "key": key}
    )
    if seen:
        return False
    return await enqueue(
        session, tenant_id, APP_KIND, "low", payload={"source": source}, dedupe_key=key
    )
