"""Fair share of the provider tokens-per-minute budget between tenants (REQ-081).

In-process sliding window (ADR-006: one api process). A tenant is active when it made a request,
granted or refused, inside the window. With n active tenants the share is limit / n. A request is
granted only when both hold: the tenant stays inside its share, and the window total stays inside
the limit. So the window total never goes above the limit. The share of idle tenants is lent
through n: a lone tenant can use the full limit. Every tenant with a request in the window counts
as active, so the unused share of a lightly active tenant is not lent; only the share of fully
idle tenants is.

A request above the share is refused while other tenants are active. A request above the limit
raises ValueError.

Accepted transient: a tenant that arrives while another tenant has filled the window waits until
grants leave the window (at most one window). The busy tenant is refused until it is back inside
its new share, so it cannot take the freed capacity.

The limiter has no lock: call it from the event loop only, not from threads.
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
        self._grants: deque[tuple[float, str, int]] = deque()
        self._last_request: dict[str, float] = {}

    def _expire(self, now: float) -> None:
        horizon = now - self._window
        while self._grants and self._grants[0][0] <= horizon:
            self._grants.popleft()
        for tenant in [t for t, seen in self._last_request.items() if seen <= horizon]:
            del self._last_request[tenant]

    def acquire(self, tenant: str, tokens: int) -> None:
        """Record a grant of `tokens`, or raise FairShareExceeded.

        Raises ValueError when tokens <= 0 or tokens > limit.
        """
        if tokens <= 0:
            raise ValueError("tokens must be positive")
        if tokens > self._limit:
            raise ValueError("tokens must not exceed the limit")
        now = self._clock()
        self._expire(now)
        self._last_request[tenant] = now
        share = self._limit / len(self._last_request)
        mine = sum(t for _, name, t in self._grants if name == tenant)
        total = sum(t for _, _, t in self._grants)
        if mine + tokens > share or total + tokens > self._limit:
            raise FairShareExceeded(tenant, self._retry_after(tenant, tokens, now))
        self._grants.append((now, tenant, tokens))

    def _retry_after(self, tenant: str, tokens: int, now: float) -> float:
        """Lower bound: earliest time both rules hold if no new request arrives.

        Replays the two events that help the tenant, in time order: a grant leaves the window,
        and the last request of another tenant leaves the window (n drops, the share rises).
        The requesting tenant stays active.
        """
        grants = list(self._grants)
        others = {t: seen for t, seen in self._last_request.items() if t != tenant}
        times = sorted(
            {at + self._window for at, _, _ in grants} | {s + self._window for s in others.values()}
        )
        for when in times:
            horizon = when - self._window
            kept = [g for g in grants if g[0] > horizon]
            n = 1 + sum(1 for seen in others.values() if seen > horizon)
            mine = sum(t for _, name, t in kept if name == tenant)
            total = sum(t for _, _, t in kept)
            if mine + tokens <= self._limit / n and total + tokens <= self._limit:
                return max(when - now, 1.0)
        return self._window
