"""State of the standard dashboards and a retry for the Data sources page (AIAD-377, REQ-094).

A response holds the state only: no job error text and no dashboard row (REQ-053).
"""

from typing import Any, Literal

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.dashboards.prebuilt import PREBUILT_COUNT
from aiad.dashboards.seed_job import KIND
from aiad.sync.queue import enqueue
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/prebuilt-dashboards", tags=["admin-connectors"])

State = Literal["none", "pending", "created", "failed"]
_COUNT = text("SELECT app.prebuilt_dashboard_count()")
# The newest job decides: an open job is pending, and a finished one is done or failed.
_NEWEST = text(
    "SELECT status FROM app.job WHERE tenant_id = :t AND kind = :kind"
    " ORDER BY created_at DESC, id LIMIT 1"
)


async def dashboard_state(session: AsyncSession, tenant: str) -> State:
    if (await session.scalar(_COUNT) or 0) >= PREBUILT_COUNT:
        return "created"
    newest = await session.scalar(_NEWEST, {"t": tenant, "kind": KIND})
    if newest in ("queued", "running"):
        return "pending"
    return "failed" if newest == "failed" else "none"


@router.get("")
async def get_state(context: AdminContext, session: TenantSession) -> dict[str, Any]:
    return {"state": await dashboard_state(session, context.tenant_id)}


@router.post("/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry(request: Request, context: AdminContext, session: TenantSession) -> Response:
    if not await enqueue(session, context.tenant_id, KIND, "low", dedupe_key=KIND):
        return problem(
            409,
            "Already queued",
            "The standard dashboards are already being created.",
            request.url.path,
        )
    return JSONResponse({"state": "pending"}, status_code=status.HTTP_202_ACCEPTED)
