"""Roles per tenant and the tenant switch (AIAD-124, REQ-051, REQ-052).

Roles are written at login (migration 0006). These calls read them and rotate the session.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

if TYPE_CHECKING:
    from aiad.auth.session import SessionInfo


class Role(StrEnum):
    MANAGEMENT = "management"
    ADMIN = "admin"
    # Policies exist (migration 0021) but v1 never grants these: no Entra group maps to them
    # and tenant_session() rejects them (REQ-054). Only the DB test fixture sets them.
    EMPLOYEE = "employee"
    TEAM_LEAD = "team_lead"
    CLIENT = "client"


INACTIVE_ROLES = frozenset({Role.EMPLOYEE, Role.TEAM_LEAD, Role.CLIENT})


@dataclass(frozen=True)
class TenantRoles:
    id: str
    name: str
    roles: tuple[str, ...]


@dataclass(frozen=True)
class Me:
    user_id: str
    name: str
    email: str
    active_tenant: str
    tenants: tuple[TenantRoles, ...]

    def to_json(self) -> dict[str, object]:
        active = next(t for t in self.tenants if t.id == self.active_tenant)
        return {
            "userId": self.user_id,
            "name": self.name,
            "email": self.email,
            "activeTenant": {"id": active.id, "name": active.name},
            "roles": list(active.roles),
            "tenants": [{"id": t.id, "name": t.name, "roles": list(t.roles)} for t in self.tenants],
        }


async def load_me(engine: AsyncEngine, session_hash: bytes) -> Me | None:
    async with engine.connect() as conn:
        rows = (
            await conn.execute(
                text("SELECT * FROM app.session_me(:h)"),
                {"h": session_hash},
            )
        ).all()
    if not rows:
        return None
    first = rows[0]
    tenants = tuple(
        TenantRoles(r.out_tenant_id, r.out_tenant_name, tuple(r.out_roles)) for r in rows
    )
    return Me(
        str(first.out_user_id), first.out_name, first.out_email, first.out_active_tenant, tenants
    )


async def switch_tenant(
    engine: AsyncEngine, old_hash: bytes, new_hash: bytes, tenant_id: str
) -> "SessionInfo | None":
    """Move the session to another tenant of the same user; the old session ID dies."""
    from aiad.auth.session import SessionInfo, share_prebuilt  # noqa: PLC0415  (session imports tenancy)

    async with engine.begin() as conn:
        row = (
            await conn.execute(
                text("SELECT * FROM app.switch_tenant(:old, :new, :tenant)"),
                {"old": old_hash, "new": new_hash, "tenant": tenant_id},
            )
        ).first()
        if row is None:
            return None
        await share_prebuilt(conn, row.out_tenant_id, row.out_user_id, row.out_roles)

    return SessionInfo(str(row.out_tenant_id), str(row.out_user_id), tuple(row.out_roles))
