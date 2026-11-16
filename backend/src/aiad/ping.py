"""Walking-skeleton route (AIAD-113). AIAD-122 removes it when auth lands."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from aiad.health import DbProbe, database_is_up, get_db_probe

router = APIRouter(tags=["skeleton"])


@router.get("/api/ping")
async def ping(
    response: Response, probe: Annotated[DbProbe, Depends(get_db_probe)]
) -> dict[str, str]:
    # Open before auth exists: SELECT 1 only (the shared probe), no tenant context, no table read.
    if not await database_is_up(probe):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"db": "down"}
    return {"db": "ok"}
