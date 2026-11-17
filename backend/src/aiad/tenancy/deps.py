"""FastAPI dependency: one tenant-scoped session per request (REQ-066)."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.tenancy.context import TenantContext, tenant_session


async def get_tenant_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Auth (AIAD-122) sets request.state.tenant_context; without it no SQL runs."""
    context: TenantContext | None = getattr(request.state, "tenant_context", None)
    async with tenant_session(request.app.state.engine, context) as session:
        yield session


# scope="function": the COMMIT in tenant_session runs before the response is sent, so a
# failed commit returns an error instead of a 2xx. The default "request" scope commits after.
TenantSession = Annotated[AsyncSession, Depends(get_tenant_session, scope="function")]
