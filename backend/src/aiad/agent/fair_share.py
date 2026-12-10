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

import heapq
import math
from collections import deque
from collections.abc import Callable
from itertools import groupby
from time import monotonic

WINDOW_SECONDS = 60.0


class FairShareExceeded(Exception):
    """The tenant is over its share while the provider budget is contended (HTTP 429)."""

    def __init__(self, tenant: str, retry_after: float) -> None:
        super().__init__(f"tenant over its fair share; retry in {math.ceil(retry_after)}s")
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
        # Running sums, so a call does not re-sum the grants.
        self._by_tenant: dict[str, int] = {}
        self._total = 0

    @property
    def limit(self) -> int:
        return self._limit

    def _expire(self, now: float) -> None:
        horizon = now - self._window
        while self._grants and self._grants[0][0] <= horizon:
            _, name, tokens = self._grants.popleft()
            self._total -= tokens
            left = self._by_tenant[name] - tokens
            if left:
                self._by_tenant[name] = left
            else:
                del self._by_tenant[name]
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
        mine = self._by_tenant.get(tenant, 0)
        if mine + tokens > share or self._total + tokens > self._limit:
            raise FairShareExceeded(tenant, self._retry_after(tenant, tokens, now))
        self._grants.append((now, tenant, tokens))
        self._by_tenant[tenant] = mine + tokens
        self._total += tokens

    def _retry_after(self, tenant: str, tokens: int, now: float) -> float:
        """Lower bound in seconds: earliest time both rules hold if no new request arrives.

        It can be below 1 s and is never negative. The caller rounds the HTTP `Retry-After`
        header up to whole seconds (AIAD-449).

        One sweep over the two events that help the tenant, in time order: a grant leaves the
        window, and the last request of another tenant leaves the window (n drops, the share
        rises). The requesting tenant stays active. Cost O((G + T) log (G + T)).
        """
        window = self._window
        # Each event: (leave time, tenant, tokens); tokens is 0 for a last-request event.
        grant_events = ((at + window, name, t) for at, name, t in self._grants)
        other_events = sorted(
            (seen + window, name, 0) for name, seen in self._last_request.items() if name != tenant
        )
        mine = self._by_tenant.get(tenant, 0)
        total = self._total
        n = 1 + len(other_events)
        events = heapq.merge(grant_events, other_events, key=lambda e: e[0])
        for when, group in groupby(events, key=lambda e: e[0]):
            for _, name, tok in group:
                if tok:
                    total -= tok
                    if name == tenant:
                        mine -= tok
                else:
                    n -= 1
            if mine + tokens <= self._limit / n and total + tokens <= self._limit:
                return float(max(when - now, 0.0))
        raise AssertionError(
            "unreachable: with all events applied mine=0, total=0, n=1"
        )  # pragma: no cover
