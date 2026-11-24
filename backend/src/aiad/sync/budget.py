"""Request budget per (tenant, source) (REQ-011, architecture section 5).

A sliding window caps requests at `quota_share` of the source's limit. Remaining-request
headers lower the cap further: under the reserve the budget slows down, and it never spends
more than `quota_share` of what the source says is left. The budget lives in memory and is
persisted to app.source_budget for the sync overview.
"""

import asyncio
import math
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.model.sync import SourceBudget
from aiad.tenancy.worker import run_job


class Clock(Protocol):
    def monotonic(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...


class SystemClock:
    def monotonic(self) -> float:
        return time.monotonic()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


@dataclass(frozen=True)
class BudgetSnapshot:
    window_limit: int
    window_seconds: int
    requests_in_window: int
    remaining: int | None
    throttled_until: datetime | None


class RequestBudget:
    """Shared by every job (backfill, incremental) of one tenant and source."""

    def __init__(
        self,
        *,
        limit: int,
        window_seconds: int,
        quota_share: float = 0.5,
        reserve: int = 0,
        clock: Clock | None = None,
    ) -> None:
        if not 0 < quota_share <= 1 or limit < 1 or window_seconds < 1:
            raise ValueError("limit, window and quota share must be positive")
        self.limit = limit
        self.window_seconds = window_seconds
        self.quota_share = quota_share
        self.reserve = reserve
        self._cap = max(1, math.floor(limit * quota_share))
        self._clock = clock or SystemClock()
        self._sent: deque[float] = deque()
        self._allowance: int | None = None
        self._remaining: int | None = None
        self._throttled_until: float | None = None
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait until one more request fits the budget, then count it."""
        async with self._lock:
            while True:
                now = self._clock.monotonic()
                while self._sent and self._sent[0] <= now - self.window_seconds:
                    self._sent.popleft()
                if self._allowance is not None and self._allowance <= 0:
                    # The share of the source's remaining quota is spent: wait one window.
                    self._allowance = None
                    self._remaining = None
                    await self._wait(self.window_seconds)
                elif len(self._sent) >= self._cap:
                    await self._wait(self._sent[0] + self.window_seconds - now)
                else:
                    break
            self._sent.append(self._clock.monotonic())
            if self._allowance is not None:
                self._allowance -= 1

    def observe_remaining(self, remaining: int) -> None:
        """Apply a remaining-request header: reserve and quota share lower the allowance."""
        self._remaining = remaining
        usable = max(0, remaining - self.reserve)
        if self._allowance is None:
            # Anchor the share on the first reading; later readings only tighten it.
            self._allowance = math.floor(usable * self.quota_share)
        else:
            self._allowance = min(self._allowance, math.floor(usable * self.quota_share))

    def mark_throttled(self, seconds: float) -> None:
        """Record the deadline before the wait starts, so a snapshot can show it."""
        self._throttled_until = self._clock.monotonic() + max(0.0, seconds)

    async def pause(self, seconds: float) -> None:
        """Wait out a source's Retry-After; every request on this budget waits too."""
        async with self._lock:
            await self._wait(seconds)

    async def _wait(self, seconds: float) -> None:
        seconds = max(0.0, seconds)
        self._throttled_until = self._clock.monotonic() + seconds
        await self._clock.sleep(seconds)
        self._throttled_until = None

    def snapshot(self) -> BudgetSnapshot:
        now = self._clock.monotonic()
        until = (
            datetime.now(UTC) + timedelta(seconds=self._throttled_until - now)
            if self._throttled_until is not None
            else None
        )
        in_window = sum(1 for sent in self._sent if sent > now - self.window_seconds)
        return BudgetSnapshot(self.limit, self.window_seconds, in_window, self._remaining, until)


def budget_for(
    settings: Settings,
    *,
    limit: int,
    window_seconds: int,
    reserve: int = 0,
    clock: Clock | None = None,
) -> RequestBudget:
    """Build a budget that uses SOURCE_QUOTA_SHARE from the settings."""
    return RequestBudget(
        limit=limit,
        window_seconds=window_seconds,
        quota_share=settings.source_quota_share,
        reserve=reserve,
        clock=clock,
    )


async def save_budget(
    engine: AsyncEngine, tenant_id: str, source: str, snapshot: BudgetSnapshot
) -> None:
    values = {
        "tenant_id": tenant_id,
        "source": source,
        "window_limit": snapshot.window_limit,
        "window_seconds": snapshot.window_seconds,
        "requests_in_window": snapshot.requests_in_window,
        "remaining": snapshot.remaining,
        "throttled_until": snapshot.throttled_until,
    }
    stmt = insert(SourceBudget).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["tenant_id", "source"],
        set_={k: v for k, v in values.items() if k not in ("tenant_id", "source")}
        | {"updated_at": datetime.now(UTC)},
    )

    async def job(session: AsyncSession) -> None:
        await session.execute(stmt)

    await run_job(engine, tenant_id, job)
