"""Audit rows for Admin changes to a connector (REQ-002, REQ-055; AIAD-367) and the review API.

The review API (REQ-056, OQ-05) lists the tenant's audit entries. The server decides per caller
which fields a row shows: role and tenant come from the session, never from the request.
Without the Management role an entry holds metadata only; the stored text (question, SQL,
result summary, admin-change detail) is for Management of the same tenant.

The row goes through the request session, so it commits or rolls back with the change.
It holds the action and the source name, plus an optional numeric detail (for example the old
and new risk thresholds): never a secret, a URL or a record value.
"""

import base64
import binascii
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.audit.writer import safe_request_id
from aiad.auth.guards import MANAGEMENT, require_admin_or_management
from aiad.logging import get_request_id
from aiad.tenancy.context import TenantContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/audit", tags=["admin-audit"])

PAGE_DEFAULT = 50
PAGE_MAX = 200

Action = Literal[
    "connector.access_saved",
    "connector.access_replaced",
    "connector.selection_changed",
    "connector.enabled_changed",
    "connector.cleanup_confirmed",
    "connector.import_started_now",
    "connector.paused",
    "connector.resumed",
    "connector.access_removed",
    "onboarding.completed",
    "settings.risk_thresholds_changed",
]

_INSERT = text(
    "INSERT INTO app.audit_event (tenant_id, user_id, request_id, step_type, tool_name,"
    " input_summary, status)"
    " VALUES (:tenant_id, :user_id, :request_id, 'admin_change', :action, :summary, 'ok')"
)


async def record_admin_change(
    session: AsyncSession,
    context: TenantContext,
    action: Action,
    source: str,
    *,
    removal_confirmed: bool = False,
    detail: str | None = None,
) -> None:
    """Insert one `admin_change` row; `source` is the API source name.

    `detail` replaces the source summary for a change that is not about a connector.
    """
    await session.execute(
        _INSERT,
        {
            "tenant_id": context.tenant_id,
            "user_id": context.user_id,
            "request_id": safe_request_id(get_request_id()),
            "action": action,
            "summary": detail
            if detail is not None
            else f"source={source}" + (" removal_confirmed=true" if removal_confirmed else ""),
        },
    )


# Filters are fixed fragments with bound values; the tenant is set twice (context and RLS).
_LIST = (
    "SELECT id, occurred_at, user_id, step_type, tool_name, tokens_in, tokens_out, cost_usd,"
    " duration_ms, status, input_summary FROM app.audit_event WHERE tenant_id = :tenant_id"
    "{filters} ORDER BY occurred_at DESC, id DESC LIMIT :limit"
)
_FILTERS = {
    "user": " AND user_id = :user",
    "tool": " AND tool_name = :tool",
    "from_": " AND occurred_at >= :from_",
    "to": " AND occurred_at <= :to",
    "after": " AND (occurred_at, id) < (:after_at, :after_id)",
}


def _encode(at: datetime, row_id: UUID) -> str:
    return base64.urlsafe_b64encode(f"{at.isoformat()}|{row_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        at, row_id = raw.split("|")
        return datetime.fromisoformat(at), UUID(row_id)
    except (ValueError, binascii.Error) as error:
        raise HTTPException(status_code=422, detail="The cursor is not valid.") from error


def _aware(value: datetime | None, name: str) -> datetime | None:
    if value is not None and value.tzinfo is None:
        raise HTTPException(status_code=422, detail=f"{name} needs a time zone.")
    return value


@router.get("")
async def list_audit(
    context: Annotated[TenantContext, Depends(require_admin_or_management)],
    session: TenantSession,
    user_id: Annotated[str | None, Query(alias="userId", min_length=1, max_length=200)] = None,
    tool: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
    cursor: Annotated[str | None, Query(max_length=300)] = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = PAGE_DEFAULT,
) -> dict[str, object]:
    full = MANAGEMENT in context.roles
    params: dict[str, object] = {"tenant_id": context.tenant_id, "limit": limit + 1}
    active: list[str] = []
    for key, value in (
        ("user", user_id),
        ("tool", tool),
        ("from_", _aware(from_, "from")),
        ("to", _aware(to, "to")),
    ):
        if value is not None:
            params[key] = value
            active.append(key)
    if cursor is not None:
        params["after_at"], params["after_id"] = _decode(cursor)
        active.append("after")
    sql = text(_LIST.format(filters="".join(_FILTERS[key] for key in active)))
    rows = (await session.execute(sql, params)).all()
    page = rows[:limit]
    items = [
        {
            "id": str(row.id),
            "at": row.occurred_at.isoformat(),
            "userId": row.user_id,
            "step": row.step_type,
            "tool": row.tool_name,
            "tokensIn": row.tokens_in,
            "tokensOut": row.tokens_out,
            "costUsd": float(row.cost_usd),
            "durationMs": row.duration_ms,
            "status": row.status,
            "content": row.input_summary if full else None,
        }
        for row in page
    ]
    more = len(rows) > limit
    return {
        "items": items,
        "nextCursor": _encode(page[-1].occurred_at, page[-1].id) if more else None,
    }
