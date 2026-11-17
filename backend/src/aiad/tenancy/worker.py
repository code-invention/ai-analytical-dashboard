"""Worker job wrapper: runs a job in a tenant-scoped transaction as role 'worker' (REQ-066)."""

from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.config import Settings
from aiad.tenancy.context import TenantContext, tenant_session

WORKER_ROLE = "worker"
WORKER_USER_ID = "worker"


def create_worker_engine(settings: Settings) -> AsyncEngine:
    """One engine for aiad_worker; pool size from DATABASE_POOL_SIZE."""
    return create_async_engine(
        settings.worker_database_url(),
        pool_size=settings.database_pool_size,
        pool_pre_ping=True,
    )


async def run_job[T](
    engine: AsyncEngine, tenant_id: str, job: Callable[[AsyncSession], Awaitable[T]]
) -> T:
    """Run the job in one transaction with the job's tenant and app.roles = 'worker'."""
    context = TenantContext(tenant_id, WORKER_USER_ID, (WORKER_ROLE,))
    async with tenant_session(engine, context) as session:
        return await job(session)
