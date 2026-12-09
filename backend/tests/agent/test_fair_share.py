import time

import pytest

from aiad.agent.fair_share import FairShareExceeded, FairShareLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _try(limiter: FairShareLimiter, tenant: str, tokens: int = 10) -> int:
    try:
        limiter.acquire(tenant, tokens)
    except FairShareExceeded:
        return 0
    return tokens


@pytest.mark.req("REQ-081")
def test_req_081_three_unequal_tenants_each_get_a_third_and_total_stays_in_limit() -> None:
    clock = FakeClock()
    limit = 300
    limiter = FairShareLimiter(limit, clock=clock)
    # unequal request sizes that divide the share of 100; every tenant asks at every tick
    sizes = {"a": 25, "b": 20, "c": 10}
    granted: list[tuple[float, str, int]] = []
    for _ in range(400):
        for tenant, tokens in sizes.items():
            got = _try(limiter, tenant, tokens)
            if got:
                granted.append((clock.now, tenant, got))
        clock.now += 0.5
    windows = {int((at - 1000.0) // 60) for at, _, _ in granted}
    # skip the first and the last, partial window
    for w in sorted(windows)[1:-1]:
        in_window = [(t, n) for at, t, n in granted if int((at - 1000.0) // 60) == w]
        per = {t: sum(n for x, n in in_window if x == t) for t in "abc"}
        assert sum(per.values()) <= limit
        for t in "abc":
            assert per[t] >= limit / 3, (w, per)
    # sliding-window check at every grant
    for at, _, _ in granted:
        assert sum(n for a2, _, n in granted if at - 60 < a2 <= at) <= limit


@pytest.mark.req("REQ-081")
def test_req_081_window_total_never_exceeds_limit_when_others_arrive_late() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(300, clock=clock)
    while _try(limiter, "a", 10):
        pass
    for tenant in ("b", "c", "d", "e"):
        assert not _try(limiter, tenant, 100)
    assert sum(t for _, _, t in limiter._grants) <= 300


@pytest.mark.req("REQ-081")
def test_req_081_late_tenant_is_served_when_grants_expire_and_busy_tenant_is_refused() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    for _ in range(10):
        assert _try(limiter, "a", 10)
        clock.now += 5
    assert not _try(limiter, "b", 40)  # window full: b waits, but now counts as active
    clock.now += 30  # the first five grants (age >= 60) have left the window
    assert not _try(limiter, "a", 10)  # a is over its new share of 50
    assert _try(limiter, "b", 40)
    assert not _try(limiter, "a", 10)


@pytest.mark.req("REQ-081")
def test_req_081_lone_tenant_can_use_the_full_limit() -> None:
    limiter = FairShareLimiter(1000, clock=FakeClock())
    assert _try(limiter, "a", 900)
    assert _try(limiter, "a", 100)
    assert not _try(limiter, "a", 1)


@pytest.mark.req("REQ-081")
def test_req_081_request_above_the_share_is_refused_while_another_tenant_is_active() -> None:
    limiter = FairShareLimiter(100, clock=FakeClock())
    assert _try(limiter, "b", 10)
    assert not _try(limiter, "a", 60)


@pytest.mark.req("REQ-081")
def test_req_081_over_share_returns_429_error_with_retry_after() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 40)
    clock.now += 10
    limiter.acquire("a", 40)
    clock.now += 10
    with pytest.raises(FairShareExceeded):
        limiter.acquire("b", 30)  # window total 80 + 30 > 100
    with pytest.raises(FairShareExceeded) as err:
        limiter.acquire("a", 10)  # share is now 50
    assert err.value.tenant == "a"
    assert err.value.retry_after == pytest.approx(40)


@pytest.mark.req("REQ-081")
def test_req_081_retry_after_waits_for_several_grants_to_expire() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 40)
    clock.now += 10
    limiter.acquire("a", 40)
    clock.now += 10
    with pytest.raises(FairShareExceeded):
        limiter.acquire("b", 30)
    with pytest.raises(FairShareExceeded) as err:
        limiter.acquire("a", 45)  # needs both grants gone: the second leaves at +70
    assert err.value.retry_after == pytest.approx(50)
    clock.now += 50
    assert _try(limiter, "a", 45)


@pytest.mark.req("REQ-081")
def test_req_081_share_returns_after_the_window_passes() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 50)
    limiter.acquire("b", 50)
    assert not _try(limiter, "a", 10)
    clock.now += 61
    assert _try(limiter, "a", 50)


@pytest.mark.req("REQ-081")
def test_req_081_idle_tenant_is_forgotten_after_the_window() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("b", 10)
    clock.now += 61
    assert _try(limiter, "a", 100)
    assert set(limiter._last_request) == {"a"}


@pytest.mark.req("REQ-081")
@pytest.mark.parametrize("tokens", [0, -5, 101])
def test_req_081_tokens_must_be_positive_and_within_the_limit(tokens: int) -> None:
    limiter = FairShareLimiter(100, clock=FakeClock())
    with pytest.raises(ValueError):
        limiter.acquire("a", tokens)
    assert not limiter._last_request


@pytest.mark.req("REQ-081")
def test_req_081_limit_must_be_positive() -> None:
    with pytest.raises(ValueError):
        FairShareLimiter(0)


@pytest.mark.req("REQ-081")
def test_req_081_retry_after_counts_the_other_tenant_leaving_the_window() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("b", 10)
    clock.now += 50
    limiter.acquire("a", 40)
    clock.now += 5
    with pytest.raises(FairShareExceeded) as err:
        limiter.acquire("a", 20)  # share 50, a holds 40; b leaves at +5, then the share is 100
    assert err.value.retry_after == pytest.approx(5)
    clock.now += err.value.retry_after
    limiter.acquire("a", 20)


@pytest.mark.req("REQ-081")
def test_req_081_a_grant_leaves_the_window_at_exactly_the_window_length() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 100)
    clock.now += 59.9
    assert not _try(limiter, "a", 10)
    clock.now += 0.1  # exactly 60.0 s after the grant: the `<=` edge in _expire
    assert _try(limiter, "a", 100)


@pytest.mark.req("REQ-081")
def test_req_081_refusal_cost_does_not_grow_with_the_number_of_grants() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(5000, clock=clock)
    tenants = [f"t{i}" for i in range(10)]
    for i in range(5000):
        clock.now += 0.001
        limiter.acquire(tenants[i % 10], 1)
    # Bound is loose on purpose: the old per-candidate rebuild needed over a minute for this
    # load, the single sweep needs well under a second.
    start = time.perf_counter()
    for _ in range(200):
        with pytest.raises(FairShareExceeded):
            limiter.acquire("t0", 1)
    assert time.perf_counter() - start < 2.0
