"""The `dashboards.seed` job: create the standard dashboards after a successful import (REQ-094)."""

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.dashboards.prebuilt import ensure_prebuilt_dashboards
from aiad.sync.queue import Job

KIND = "dashboards.seed"
logger = structlog.get_logger()


async def handle_seed(session: AsyncSession, job: Job) -> None:
    created = await ensure_prebuilt_dashboards(session)
    logger.info("dashboards.seed", tenant_id=job.tenant_id, created=len(created))
