"""People-mapping API for the Admin (AIAD-139, REQ-018).

The unmatched list shows name, email and sources only (architecture section 8). Both routes call
database functions, because aiad_app has no grant on the core tables (migration 0019).
"""

import uuid

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.types import Text

from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.sync.queue import enqueue
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/people", tags=["admin-people"])

_UNMATCHED = text(
    "SELECT out_person_id, out_name, out_email, out_sources FROM core.admin_unmatched_people()"
)
_SET = text("SELECT core.admin_set_identities(:person, :sources, :ids)").bindparams(
    bindparam("sources", type_=ARRAY(Text)), bindparam("ids", type_=ARRAY(Text))
)


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: str = Field(min_length=1, max_length=40)
    externalId: str = Field(min_length=1, max_length=200)  # noqa: N815


class IdentitiesBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identities: list[Identity] = Field(max_length=50)


@router.get("/unmatched")
async def list_unmatched(_: AdminContext, session: TenantSession) -> list[dict[str, object]]:
    rows = (await session.execute(_UNMATCHED)).all()
    return [
        {
            "id": str(r.out_person_id),
            "name": r.out_name,
            "email": r.out_email,
            "sources": r.out_sources,
        }
        for r in rows
    ]


@router.put("/{person_id}/identities", response_model=None)
async def set_identities(
    person_id: uuid.UUID, body: IdentitiesBody, context: AdminContext, session: TenantSession
) -> Response:
    """Link exactly these identities to the person as a manual override (all or nothing)."""
    path = f"/api/admin/people/{person_id}/identities"
    pairs = sorted(set(body.identities), key=lambda i: (i.source, i.externalId))
    result = await session.execute(
        _SET,
        {
            "person": person_id,
            "sources": [i.source for i in pairs],
            "ids": [i.externalId for i in pairs],
        },
    )
    found = result.scalar_one()
    if found == -1:
        return problem(404, "Not found", "The person does not exist.", path)
    if found != len(pairs):
        # The function changed nothing; the Admin named an identity that no sync has stored.
        return problem(422, "Unknown identity", "An identity is not known to AIAD.", path)
    if pairs:
        # Hours are aggregated per person, so the aggregates need a rebuild after the move.
        await enqueue(
            session,
            context.tenant_id,
            "aggregate.refresh",
            "high",
            dedupe_key="aggregate.refresh:people",
        )
    return JSONResponse({"personId": str(person_id), "identities": len(pairs)})
