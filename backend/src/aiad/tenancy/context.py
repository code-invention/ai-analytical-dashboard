"""Tenant context per transaction (REQ-066, architecture section 3.2).

Every session starts its transaction with set_config(..., true), the parameterised form of
SET LOCAL. The values end with the transaction, so a pooled connection never keeps them.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.auth.roles import INACTIVE_ROLES

_SET_CONTEXT = text(
    "SELECT set_config('app.tenant_id', :tenant_id, true),"
    " set_config('app.user_id', :user_id, true),"
    " set_config('app.roles', :roles, true)"
)


class MissingTenantContextError(Exception):
    """A session was requested without a valid tenant context."""


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    user_id: str
    roles: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.user_id:
            raise MissingTenantContextError("tenant_id and user_id are required")
        # RLS policies split app.roles on commas.
        if any(not role or "," in role for role in self.roles):
            raise MissingTenantContextError("roles must be non-empty and contain no comma")
        if inactive := INACTIVE_ROLES.intersection(self.roles):
            raise MissingTenantContextError(f"roles are inactive in v1: {sorted(inactive)}")


@asynccontextmanager
async def tenant_session(
    engine: AsyncEngine, context: TenantContext | None
) -> AsyncIterator[AsyncSession]:
    """Open a session whose transaction carries the tenant context; commit on success."""
    if context is None:
        raise MissingTenantContextError("no tenant context for this session")
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        await session.execute(
            _SET_CONTEXT,
            {
                "tenant_id": context.tenant_id,
                "user_id": context.user_id,
                "roles": ",".join(context.roles),
            },
        )
        yield session
