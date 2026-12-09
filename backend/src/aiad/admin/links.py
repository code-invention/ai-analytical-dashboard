"""Client and project link suggestions for the Admin mapping screen (AIAD-157, REQ-017).

Both routes call database functions, because aiad_app has no grant on the core tables
(migration 0027). Confirming writes the link to core.source_ref; rejecting is final.
"""

import uuid

from fastapi import APIRouter, Response
from sqlalchemy import text

from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/link-suggestions", tags=["admin-mapping"])

_LIST = text("SELECT * FROM core.admin_list_link_suggestions()")
_DECIDE = text("SELECT core.admin_decide_link_suggestion(:id, :accept)")


@router.get("")
async def list_suggestions(_: AdminContext, session: TenantSession) -> list[dict[str, object]]:
    rows = (await session.execute(_LIST)).all()
    return [
        {
            "id": str(r.out_id),
            "entityType": r.out_entity_type,
            "aiadRecord": {"id": str(r.out_entity_id), "name": r.out_entity_name},
            "sourceRecord": {
                "source": r.out_source,
                "sourceId": r.out_source_id,
                "name": r.out_source_name,
            },
            "confidence": float(r.out_confidence),
            "reason": r.out_reason,
        }
        for r in rows
    ]


async def _decide(
    suggestion_id: uuid.UUID, accept: bool, session: TenantSession, action: str
) -> Response:
    path = f"/api/admin/link-suggestions/{suggestion_id}/{action}"
    result = (await session.execute(_DECIDE, {"id": suggestion_id, "accept": accept})).scalar_one()
    if result == -1:
        return problem(404, "Not found", "The suggestion does not exist.", path)
    if result == -2:
        return problem(409, "Already decided", "The suggestion has a decision already.", path)
    if result == -3:
        return problem(409, "Already linked", "The source record is linked already.", path)
    return Response(status_code=204)


@router.post("/{suggestion_id}/confirm", response_model=None)
async def confirm(suggestion_id: uuid.UUID, _: AdminContext, session: TenantSession) -> Response:
    return await _decide(suggestion_id, True, session, "confirm")


@router.post("/{suggestion_id}/reject", response_model=None)
async def reject(suggestion_id: uuid.UUID, _: AdminContext, session: TenantSession) -> Response:
    return await _decide(suggestion_id, False, session, "reject")
