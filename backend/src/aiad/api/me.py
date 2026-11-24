"""GET /api/me and PUT /api/me/active-tenant (AIAD-124, REQ-051, REQ-052)."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.auth.roles import load_me, switch_tenant
from aiad.auth.session import (
    SESSION_COOKIE,
    hash_session_id,
    new_session_id,
    problem,
    set_session_cookie,
)
from aiad.config import Settings

router = APIRouter(tags=["me"])


class ActiveTenantBody(BaseModel):
    tenantId: str = Field(min_length=1, max_length=64)  # noqa: N815


@router.get("/api/me")
async def get_me(request: Request) -> Response:
    engine: AsyncEngine = request.app.state.engine
    # The guard already proved the cookie; the hash is read again to find the user's tenants.
    me = await load_me(engine, hash_session_id(request.cookies[SESSION_COOKIE]))
    if me is None:
        return problem(401, "Unauthorized", "A valid session is required.", request.url.path)
    return JSONResponse(me.to_json())


@router.put("/api/me/active-tenant")
async def put_active_tenant(body: ActiveTenantBody, request: Request) -> Response:
    engine: AsyncEngine = request.app.state.engine
    settings: Settings = request.app.state.settings
    old_hash = hash_session_id(request.cookies[SESSION_COOKIE])
    new_id = new_session_id()
    switched = await switch_tenant(engine, old_hash, hash_session_id(new_id), body.tenantId)
    if switched is None:
        return problem(403, "No access", "You have no role in that tenant.", request.url.path)
    me = await load_me(engine, hash_session_id(new_id))
    if me is None:
        return problem(401, "Unauthorized", "A valid session is required.", request.url.path)
    response = JSONResponse(me.to_json())
    set_session_cookie(response, new_id, settings.session_absolute_hours * 3600)
    return response
