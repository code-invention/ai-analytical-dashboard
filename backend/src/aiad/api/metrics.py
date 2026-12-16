"""Metric definition endpoint (AIAD-142, REQ-020).

Admin or Management read. The list is fixed: the definitions ship with the code, and nobody
drafts or approves one (Tech Lead, 2026-12-15).
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from aiad.auth.guards import require_admin_or_management
from aiad.metrics.definitions import DEFINITIONS
from aiad.tenancy.context import TenantContext

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

ReaderContext = Annotated[TenantContext, Depends(require_admin_or_management)]


@router.get("")
async def list_metrics(context: ReaderContext) -> list[dict[str, str]]:
    return [definition.to_json() for definition in DEFINITIONS]
