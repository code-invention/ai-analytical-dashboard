"""Fair share of the provider tokens-per-minute budget between tenants (REQ-081).

In-process sliding window (ADR-006: one api process). A tenant is active while it has grants in
the window. A grant is allowed when the tenant stays inside its share (limit / active tenants),
or when the whole window stays inside the limit, so idle share is lent to busy tenants. A
tenant inside its share is never refused, so a busy tenant cannot lock out a new one.
"""

from collections import deque
from collections.abc import Callable
from time import monotonic

WINDOW_SECONDS = 60.0


class FairShareExceeded(Exception):
    """The tenant is over its share while the provider budget is contended (HTTP 429)."""

    def __init__(self, tenant: str, retry_after: float) -> None:
        super().__init__(f"tenant over its fair share; retry in {retry_after:.0f}s")
        self.tenant = tenant
        self.retry_after = retry_after


class FairShareLimiter:
    def __init__(
        self, limit: int, *, clock: Callable[[], float] = monotonic, window: float = WINDOW_SECONDS
    ) -> None:
        if limit <= 0:
            raise ValueError("limit must be positive")
        self._limit = limit
        self._clock = clock
        self._window = window
        self._grants: dict[str, deque[tuple[float, int]]] = {}

    def _used(self, tenant: str, now: float) -> int:
        events = self._grants.get(tenant)
        if events is None:
            return 0
        while events and events[0][0] <= now - self._window:
            events.popleft()
        if not events:
            del self._grants[tenant]
            return 0
        return sum(tokens for _, tokens in events)

    def acquire(self, tenant: str, tokens: int) -> None:
        """Record a grant of `tokens`, or raise FairShareExceeded."""
        now = self._clock()
        used = {t: self._used(t, now) for t in list(self._grants)}
        mine = used.get(tenant, 0)
        active = len(used | {tenant: mine})
        within_share = mine + tokens <= self._limit / active
        within_limit = sum(used.values()) + tokens <= self._limit
        if not (within_share or within_limit):
            oldest = self._grants[tenant][0][0] if tenant in self._grants else now
            raise FairShareExceeded(tenant, max(oldest + self._window - now, 1.0))
        self._grants.setdefault(tenant, deque()).append((now, tokens))
