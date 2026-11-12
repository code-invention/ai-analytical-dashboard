import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

DbProbe = Callable[[], Awaitable[None]]

PROBE_TIMEOUT_SECONDS = 2.0

router = APIRouter(tags=["health"])
logger = structlog.get_logger()


class HealthStatus(BaseModel):
    status: str


async def database_is_up(probe: DbProbe) -> bool:
    """Run the probe; any error or a timeout means the database is down."""
    try:
        async with asyncio.timeout(PROBE_TIMEOUT_SECONDS):
            await probe()
    except Exception as exc:
        # Class name only: driver messages can carry the host or role.
        logger.warning("health_db_probe_failed", error_type=type(exc).__name__)
        return False
    return True


def create_probe_engine(url: URL | str) -> AsyncEngine:
    """Pool-less engine: each probe opens a fresh connection, so none is reused after a restart."""
    return create_async_engine(
        url,
        poolclass=NullPool,
        connect_args={"connect_timeout": int(PROBE_TIMEOUT_SECONDS)},
    )


def get_db_probe(request: Request) -> DbProbe:
    engine: AsyncEngine = request.app.state.probe_engine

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
