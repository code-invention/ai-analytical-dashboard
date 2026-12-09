import pytest

from aiad.agent.fair_share import FairShareExceeded, FairShareLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _try(limiter: FairShareLimiter, tenant: str, tokens: int = 10) -> bool:
    try:
        limiter.acquire(tenant, tokens)
    except FairShareExceeded:
        return False
    return True


@pytest.mark.req("REQ-081")
def test_req_081_three_tenants_at_full_load_each_get_a_third_of_1000_requests() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(3000, clock=clock)
    grants = {"a": 0, "b": 0, "c": 0}
    for i in range(1000):
        tenant = "abc"[i % 3]
        grants[tenant] += _try(limiter, tenant)
        clock.now += 0.1
    total = sum(grants.values())
    assert total > 0
    assert all(count >= total / 3 - 1 for count in grants.values())


@pytest.mark.req("REQ-081")
def test_req_081_greedy_tenant_cannot_take_more_than_a_share_once_others_arrive() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(300, clock=clock)
    while _try(limiter, "a"):
        pass
    # b and c arrive while a holds the whole budget: each still gets its share of 100
    for tenant in ("b", "c"):
        assert _try(limiter, tenant, 100)
    assert not _try(limiter, "a")
    assert not _try(limiter, "b")


@pytest.mark.req("REQ-081")
def test_req_081_idle_share_is_lent_to_a_busy_tenant() -> None:
    limiter = FairShareLimiter(1000, clock=FakeClock())
    assert _try(limiter, "a", 900)
    assert not _try(limiter, "a", 200)


@pytest.mark.req("REQ-081")
def test_req_081_over_share_returns_429_error_with_retry_after() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 100)
    limiter.acquire("b", 50)
    clock.now += 20
    with pytest.raises(FairShareExceeded) as err:
        limiter.acquire("a", 10)
    assert err.value.tenant == "a"
    assert err.value.retry_after == pytest.approx(40)


@pytest.mark.req("REQ-081")
def test_req_081_share_returns_after_the_window_passes() -> None:
    clock = FakeClock()
    limiter = FairShareLimiter(100, clock=clock)
    limiter.acquire("a", 100)
    limiter.acquire("b", 50)
    assert not _try(limiter, "a")
    clock.now += 61
    assert _try(limiter, "a", 100)


@pytest.mark.req("REQ-081")
def test_req_081_limit_must_be_positive() -> None:
    with pytest.raises(ValueError):
        FairShareLimiter(0)
