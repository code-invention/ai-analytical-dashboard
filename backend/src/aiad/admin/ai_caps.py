"""Monthly AI caps of the tenant for the Admin (REQ-060, REQ-081).

GET adds month-to-date usage and a warning flag at 80% of a cap. A null cap means no limit.
"""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from aiad.agent.guard import CapGuard, CapStatus
from aiad.auth.guards import AdminContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/ai-caps", tags=["admin-ai"])

_UPSERT = text(
    "INSERT INTO app.ai_cap (tenant_id, monthly_token_cap, monthly_cost_cap_usd)"
    " VALUES (:tenant_id, :tokens, :cost)"
    " ON CONFLICT (tenant_id) DO UPDATE SET monthly_token_cap = :tokens,"
    " monthly_cost_cap_usd = :cost, updated_at = now()"
)


class CapsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monthlyTokenCap: Annotated[int, Field(gt=0, le=10**13)] | None = None  # noqa: N815
    monthlyCostCapUsd: Annotated[Decimal, Field(gt=0, le=10**9, decimal_places=2)] | None = None  # noqa: N815


def _view(status: CapStatus) -> dict[str, object]:
    return {
        "monthlyTokenCap": status.token_cap,
        "monthlyCostCapUsd": None if status.cost_cap_usd is None else float(status.cost_cap_usd),
        "monthToDateTokens": status.tokens,
        "monthToDateCostUsd": float(status.cost_usd),
        "warning": status.warning,
    }


@router.get("")
async def get_caps(request: Request, context: AdminContext) -> dict[str, object]:
    guard: CapGuard = request.app.state.cap_guard
    return _view(await guard.status(context))


@router.put("")
async def put_caps(
    body: CapsBody, context: AdminContext, session: TenantSession
) -> dict[str, object]:
    await session.execute(
        _UPSERT,
        {
            "tenant_id": context.tenant_id,
            "tokens": body.monthlyTokenCap,
            "cost": body.monthlyCostCapUsd,
        },
    )
    return {
        "monthlyTokenCap": body.monthlyTokenCap,
        "monthlyCostCapUsd": (
            None if body.monthlyCostCapUsd is None else float(body.monthlyCostCapUsd)
        ),
    }
