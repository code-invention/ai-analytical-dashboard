"""AI tokens and cost per day or month for the Admin, with the share of the caps (REQ-059).

Totals come from app.audit_event (UTC buckets; admin changes are no AI usage). The share is
month-to-date usage over the monthly cap (REQ-060); it is null when no cap is set.
"""

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import text

from aiad.auth.guards import AdminContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/ai-usage", tags=["admin-ai"])

DAYS = 30
MONTHS = 12

# The unit is a fixed literal from the Literal type below, never user text.
_BUCKETS = (
    "SELECT date_trunc('{unit}', occurred_at AT TIME ZONE 'UTC')::date AS bucket,"
    " COALESCE(sum(tokens_in + tokens_out), 0) AS tokens, COALESCE(sum(cost_usd), 0) AS cost"
    " FROM app.audit_event"
    " WHERE step_type <> 'admin_change'"
    " AND occurred_at >= date_trunc('{unit}', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
    " - make_interval({unit}s => :back)"
    " GROUP BY bucket ORDER BY bucket"
)
_MONTH_TO_DATE = text(
    "SELECT COALESCE(sum(tokens_in + tokens_out), 0), COALESCE(sum(cost_usd), 0)"
    " FROM app.audit_event WHERE step_type <> 'admin_change'"
    " AND occurred_at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
)
_CAPS = text("SELECT monthly_token_cap, monthly_cost_cap_usd FROM app.ai_cap")
_QUERIES = {
    "day": (text(_BUCKETS.format(unit="day")), DAYS - 1),
    "month": (text(_BUCKETS.format(unit="month")), MONTHS - 1),
}


def _share(used: Decimal | int, cap: Decimal | int | None) -> float | None:
    return None if cap is None else float(Decimal(used) / Decimal(cap))


@router.get("")
async def get_ai_usage(
    context: AdminContext,
    session: TenantSession,
    granularity: Annotated[Literal["day", "month"], Query()] = "day",
) -> dict[str, object]:
    query, back = _QUERIES[granularity]
    rows = (await session.execute(query, {"back": back})).all()
    tokens, cost = (await session.execute(_MONTH_TO_DATE)).one()
    caps = (await session.execute(_CAPS)).first()
    token_cap, cost_cap = (caps[0], caps[1]) if caps else (None, None)
    return {
        "granularity": granularity,
        "buckets": [
            {"date": row[0].isoformat(), "tokens": int(row[1]), "costUsd": float(row[2])}
            for row in rows
        ],
        "monthToDate": {
            "tokens": int(tokens),
            "costUsd": float(cost),
            "monthlyTokenCap": token_cap,
            "monthlyCostCapUsd": None if cost_cap is None else float(cost_cap),
            "shareOfTokenCap": _share(tokens, token_cap),
            "shareOfCostCap": _share(cost, cost_cap),
        },
    }
