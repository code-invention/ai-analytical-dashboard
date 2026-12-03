"""GET /api/clients and GET /api/clients/{id}/360 (AIAD-182, REQ-030, REQ-017, REQ-053).

Management of the active tenant only (the guard sits in main.py). Both routes read curated
views, because aiad_app has no grant on the core tables (migrations 0031 and 0032).
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from aiad.auth.session import problem
from aiad.dashboards import client360
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.get("")
async def list_clients(
    session: TenantSession, q: Annotated[str | None, Query(max_length=200)] = None
) -> list[dict[str, str]]:
    return await client360.list_clients(session, q or None)


@router.get("/{client_id}/360", response_model=None)
async def get_client_360(
    client_id: uuid.UUID,
    session: TenantSession,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
) -> Response:
    if start is not None and end is not None and start > end:
        return problem(
            422, "Invalid date range", "from must not be after to.", f"/api/clients/{client_id}/360"
        )
    body = await client360.client_360(session, client_id, start, end)
    if body is None:
        return problem(
            404, "Not found", "The client does not exist.", f"/api/clients/{client_id}/360"
        )
    return JSONResponse(body)
