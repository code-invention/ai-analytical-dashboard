"""GET /api/freshness: last successful sync and last status per source (AIAD-156, REQ-013, REQ-075).

Admin or Management of the active tenant. The sources are the tenant's enabled connectors;
RLS and the tenant filter both limit the rows to the active tenant.
"""

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text

from aiad.auth.guards import require_admin_or_management
from aiad.tenancy.context import TenantContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/freshness", tags=["query"])

ReaderContext = Annotated[TenantContext, Depends(require_admin_or_management)]

# REQ-075: a polled source needs a successful sync less than 60 minutes old.
STALE_AFTER = timedelta(minutes=60)

# Runs of different job types overlap, so the last finished run is chosen by ended_at.
_SOURCES = text(
    "SELECT c.source, ok.ended_at AS last_success, fin.status AS last_status"
    " FROM app.connector c"
    " LEFT JOIN LATERAL (SELECT r.status FROM app.sync_run r"
    "  WHERE r.tenant_id = c.tenant_id AND r.source = c.source AND r.ended_at IS NOT NULL"
    "  ORDER BY r.ended_at DESC, r.started_at DESC LIMIT 1) fin ON true"
    " LEFT JOIN LATERAL (SELECT r.ended_at FROM app.sync_run r"
    "  WHERE r.tenant_id = c.tenant_id AND r.source = c.source AND r.status = 'success'"
    "  ORDER BY r.ended_at DESC, r.started_at DESC LIMIT 1) ok ON true"
    " WHERE c.tenant_id = :tenant_id AND c.enabled ORDER BY c.source"
)


def classify(
    last_success: datetime | None, last_status: str | None, now: datetime
) -> tuple[str, str]:
    """Return the freshness status and a text message that never relies on color."""
    if last_status == "failed":
        return "failed", "The last sync failed."
    if last_success is None:
        return "not_connected", "No sync has finished yet."
    minutes = int((now - last_success).total_seconds() // 60)
    if now - last_success >= STALE_AFTER:
        return "stale", f"The last successful sync is {minutes} minutes old."
    return "ok", "Data is current."


@router.get("")
async def get_freshness(
    request: Request, context: ReaderContext, session: TenantSession
) -> list[dict[str, object]]:
    now: datetime = request.app.state.clock()
    rows = await session.execute(_SOURCES, {"tenant_id": context.tenant_id})
    result: list[dict[str, object]] = []
    for row in rows:
        status, message = classify(row.last_success, row.last_status, now)
        result.append(
            {
                "source": row.source,
                "lastSuccessAt": row.last_success.isoformat() if row.last_success else None,
                "status": status,
                "message": message,
            }
        )
    return result
