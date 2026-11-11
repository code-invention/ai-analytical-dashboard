import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

DbProbe = Callable[[], Awaitable[None]]

PROBE_TIMEOUT_SECONDS = 2.0

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: str


async def database_is_up(probe: DbProbe) -> bool:
    """Run the probe; any error or a timeout means the database is down."""
    try:
        async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
            await probe()
    except Exception:
        return False
    return True


def get_db_probe(request: Request) -> DbProbe:
    engine: AsyncEngine = request.app.state.engine

    async def probe() -> None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    return probe


@router.get("/health", response_model=HealthStatus)
async def health(
    response: Response, probe: Annotated[DbProbe, Depends(get_db_probe)]
) -> HealthStatus:
    # Body stays {"status": "ok"} for both codes: no versions, data or secrets (REQ-062).
    if not await database_is_up(probe):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthStatus(status="ok")
