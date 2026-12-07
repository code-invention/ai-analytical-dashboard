"""Monthly AI cap check for the guard node (REQ-060, REQ-081, ADR-006).

Month-to-date usage comes from app.audit_event (UTC calendar month) and is cached per tenant for
one minute, so a burst of questions does not run a sum each time. The cache is skipped once the
cached usage is at 80% of a cap or more, so the cap is hit within the requests already in
progress (REQ-081). The caps are read on every check, so a saved cap applies to the next
question. In-flight requests can pass the cap by their own cost: the cap is checked before a
question, not during it.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.agent.graph import GuardCheck
from aiad.tenancy.context import TenantContext, tenant_session

CACHE_SECONDS = 60
WARN_SHARE = Decimal("0.8")
CAP_MESSAGE = "The monthly AI limit of your organisation is reached. Please ask an Admin."

_USAGE = text(
    "SELECT COALESCE(sum(tokens_in + tokens_out), 0), COALESCE(sum(cost_usd), 0)"
    " FROM app.audit_event"
    " WHERE occurred_at >= date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
    " AND step_type <> 'admin_change'"
)
_CAPS = text("SELECT monthly_token_cap, monthly_cost_cap_usd FROM app.ai_cap")


class CapReachedError(Exception):
    """The tenant used up a monthly cap; the API answers 429 and calls no provider."""


@dataclass(frozen=True)
class CapStatus:
    tokens: int
    cost_usd: Decimal
    token_cap: int | None
    cost_cap_usd: Decimal | None

    @property
    def token_share(self) -> Decimal | None:
        return None if self.token_cap is None else Decimal(self.tokens) / self.token_cap

    @property
    def cost_share(self) -> Decimal | None:
        return None if self.cost_cap_usd is None else self.cost_usd / self.cost_cap_usd

    @property
    def top_share(self) -> Decimal:
        return max(
            (s for s in (self.token_share, self.cost_share) if s is not None), default=Decimal(0)
        )

    @property
    def blocked(self) -> bool:
        return self.top_share >= 1

    @property
    def warning(self) -> bool:
        """80% of a cap or more, and not yet at it; the Admin sees this flag."""
        return WARN_SHARE <= self.top_share < 1


class CapGuard:
    def __init__(self, engine: AsyncEngine, clock: Callable[[], float] = time.monotonic) -> None:
        self._engine = engine
        self._clock = clock
        self._usage: dict[str, tuple[float, int, Decimal]] = {}

    async def status(self, context: TenantContext) -> CapStatus:
        async with tenant_session(self._engine, context) as session:
            row = (await session.execute(_CAPS)).first()
            token_cap, cost_cap = (row[0], row[1]) if row else (None, None)
            now = self._clock()
            cached = self._usage.get(context.tenant_id)
            if cached is not None and now - cached[0] < CACHE_SECONDS:
                status = CapStatus(cached[1], cached[2], token_cap, cost_cap)
                if status.top_share < WARN_SHARE:
                    return status
            tokens, cost = (await session.execute(_USAGE)).one()
            self._usage[context.tenant_id] = (now, int(tokens), Decimal(cost))
        return CapStatus(int(tokens), Decimal(cost), token_cap, cost_cap)

    async def ensure_under_cap(self, context: TenantContext) -> CapStatus:
        status = await self.status(context)
        if status.blocked:
            raise CapReachedError(CAP_MESSAGE)
        return status

    def guard_check(self, context: TenantContext) -> GuardCheck:
        """The check for build_graph: a refusal text at the cap, so the model gets no call."""

        async def check() -> str | None:
            return CAP_MESSAGE if (await self.status(context)).blocked else None

        return check
