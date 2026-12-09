"""Audit rows for Admin changes to a connector (REQ-002, REQ-055; AIAD-367).

The row goes through the request session, so it commits or rolls back with the change.
It holds the action and the source name only: never a secret, a URL or a record value.
"""

from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.audit.writer import safe_request_id
from aiad.logging import get_request_id
from aiad.tenancy.context import TenantContext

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
) -> None:
    """Insert one `admin_change` row; `source` is the API source name."""
    await session.execute(
        _INSERT,
        {
            "tenant_id": context.tenant_id,
            "user_id": context.user_id,
            "request_id": safe_request_id(get_request_id()),
            "action": action,
            "summary": f"source={source}"
            + (" removal_confirmed=true" if removal_confirmed else ""),
        },
    )
