from collections.abc import Iterator

import httpx
import pytest
import respx

from aiad.config import Settings
from aiad.sync.budget import BudgetSnapshot, RequestBudget, budget_for
from aiad.sync.http import (
    MAX_RETRIES,
    ForbiddenMethodError,
    InvalidBaseUrlError,
    RateLimitedError,
    SourceClient,
    validate_base_url,
)
from aiad.sync.oauth_tokens import SourceAccessEnded
from sync.bearer import FakeBearer
from sync.recorder import CallRecorder, WriteMethodError

BASE = "https://acme.mocoapp.com"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _ok(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True})


def _budget(clock: FakeClock, *, limit: int = 120, reserve: int = 0) -> RequestBudget:
    return RequestBudget(limit=limit, window_seconds=120, reserve=reserve, clock=clock)


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.mark.req("REQ-011")
async def test_req011_429_waits_retry_after_and_retries_without_failing(
    router: respx.MockRouter,
) -> None:
    clock = FakeClock()
    answers = iter([httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200)])
    recorder = CallRecorder(lambda _: next(answers))
    recorder.install(router)
    async with SourceClient("moco", BASE, _budget(clock)) as client:
        response = await client.get("/api/v1/projects")
    assert response.status_code == 200
    assert clock.sleeps == [3.0]
    assert len(recorder.calls) == 2


@pytest.mark.req("REQ-011")
async def test_req011_429_forever_raises_after_max_retries(router: respx.MockRouter) -> None:
    clock = FakeClock()
    recorder = CallRecorder(lambda _: httpx.Response(429, headers={"Retry-After": "1"}))
    recorder.install(router)
    async with SourceClient("moco", BASE, _budget(clock, limit=1000)) as client:
        with pytest.raises(RateLimitedError):
            await client.get("/api/v1/projects")
    assert len(recorder.calls) == MAX_RETRIES + 1


@pytest.mark.req("REQ-011")
async def test_req011_retry_after_date_and_garbage_fall_back(router: respx.MockRouter) -> None:
    clock = FakeClock()
    answers = iter(
        [
            httpx.Response(429, headers={"Retry-After": "soon"}),
            httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
            httpx.Response(200),
        ]
    )
    CallRecorder(lambda _: next(answers)).install(router)
    async with SourceClient("moco", BASE, _budget(clock)) as client:
        await client.get("/api/v1/projects")
    assert clock.sleeps == [30.0, 0.0]


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE", "POST", "post"])
async def test_req067_write_methods_raise_before_sending(
    router: respx.MockRouter, method: str
) -> None:
    recorder = CallRecorder(_ok)
    recorder.install(router)
    async with SourceClient("moco", BASE, _budget(FakeClock())) as client:
        with pytest.raises(ForbiddenMethodError):
            await client.request(method, "/api/v1/projects")
    assert recorder.calls == []


@pytest.mark.req("REQ-067")
async def test_req067_allow_listed_post_search_is_sent(router: respx.MockRouter) -> None:
    recorder = CallRecorder(_ok, allowed_posts={"/rest/api/3/search/jql"})
    recorder.install(router)
    async with SourceClient(
        "moco", BASE, _budget(FakeClock()), post_allowlist={"/rest/api/3/search/jql"}
    ) as client:
        await client.request("POST", "/rest/api/3/search/jql", json={"jql": "project = X"})
        with pytest.raises(ForbiddenMethodError):
            await client.request("POST", "/rest/api/3/issue")
    assert [c.method for c in recorder.calls] == ["POST"]


@pytest.mark.req("REQ-067")
async def test_req067_recorder_fails_on_any_write_method(router: respx.MockRouter) -> None:
    CallRecorder(_ok).install(router)
    async with httpx.AsyncClient(base_url=BASE) as raw:
        with pytest.raises(WriteMethodError):
            await raw.delete("/api/v1/projects/1")


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("path", ["//evil.example/x", "https://evil.example/x", "api/v1"])
async def test_req067_path_must_stay_on_the_base_url(router: respx.MockRouter, path: str) -> None:
    recorder = CallRecorder(_ok)
    recorder.install(router)
    async with SourceClient("moco", BASE, _budget(FakeClock())) as client:
        with pytest.raises(ValueError, match="relative"):
            await client.get(path)
    assert recorder.calls == []


@pytest.mark.req("REQ-011")
async def test_req011_moco_sends_at_most_60_requests_per_2_minutes(
    router: respx.MockRouter,
) -> None:
    clock = FakeClock()
    recorder = CallRecorder(_ok)
    recorder.install(router)
    budget = _budget(clock)  # MOCO: 120 per 2 minutes, share 0.5
    async with SourceClient("moco", BASE, budget) as backfill:
        async with SourceClient("moco", BASE, budget) as incremental:
            start = clock.now
            for i in range(70):
                await (backfill if i % 2 else incremental).get("/api/v1/activities")
    # The 61st request waited for the first one to leave the 120 s window.
    assert clock.sleeps == [120.0]
    assert clock.now - start == 120.0
    assert len(recorder.calls) == 70


@pytest.mark.req("REQ-011")
async def test_req011_remaining_header_under_reserve_slows_down(router: respx.MockRouter) -> None:
    clock = FakeClock()
    CallRecorder(lambda _: httpx.Response(200, headers={"X-RateLimit-Remaining": "5"})).install(
        router
    )
    async with SourceClient("moco", BASE, _budget(clock, reserve=10)) as client:
        await client.get("/a")
        await client.get("/b")
    assert clock.sleeps == [120.0]


@pytest.mark.req("REQ-011")
async def test_req011_uses_at_most_half_of_the_remaining_quota(router: respx.MockRouter) -> None:
    clock = FakeClock()
    CallRecorder(lambda _: httpx.Response(200, headers={"RateLimit-Remaining": "10"})).install(
        router
    )
    async with SourceClient("moco", BASE, _budget(clock, limit=1000)) as client:
        for _ in range(7):
            await client.get("/a")
    # The first reading (10) allows 5 more requests; the 7th waits one window.
    assert clock.sleeps == [120.0]


@pytest.mark.req("REQ-011")
async def test_req011_snapshot_is_reported_to_the_store(router: respx.MockRouter) -> None:
    clock = FakeClock()
    CallRecorder(lambda _: httpx.Response(200, headers={"X-RateLimit-Remaining": "80"})).install(
        router
    )
    seen: list[BudgetSnapshot] = []

    async def store(snapshot: BudgetSnapshot) -> None:
        seen.append(snapshot)

    async with SourceClient("moco", BASE, _budget(clock), on_budget=store) as client:
        await client.get("/a")
    assert (seen[-1].requests_in_window, seen[-1].remaining) == (1, 80)
    assert (seen[-1].window_limit, seen[-1].window_seconds) == (120, 120)


@pytest.mark.req("REQ-011")
def test_req011_budget_rejects_bad_parameters() -> None:
    with pytest.raises(ValueError):
        RequestBudget(limit=0, window_seconds=120)
    with pytest.raises(ValueError):
        RequestBudget(limit=10, window_seconds=120, quota_share=1.5)


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    ("source", "url"),
    [
        ("moco", "https://10.0.0.1"),
        ("moco", "https://[::1]"),
        ("moco", "https://127.0.0.1"),
        ("moco", "http://acme.mocoapp.com"),
        ("moco", "https://acme.mocoapp.com:8443"),
        ("moco", "https://mocoapp.com"),
        ("moco", "https://acme.mocoapp.com.evil.example"),
        ("moco", "https://user:pw@acme.mocoapp.com"),
        ("moco", "https://localhost"),
        ("jira", "https://acme.mocoapp.com"),
        ("unknown", "https://acme.mocoapp.com"),
        ("moco", "https://acme.mocoapp.com:notaport"),
        ("moco", r"https://evil.com\.mocoapp.com"),
        ("moco", "https://evil.com%2f.mocoapp.com"),
        ("moco", "https://127.0.0.1%2f.mocoapp.com"),
    ],
)
def test_req067_base_url_outside_the_allow_list_is_rejected(source: str, url: str) -> None:
    with pytest.raises(InvalidBaseUrlError):
        validate_base_url(source, url)
    with pytest.raises(InvalidBaseUrlError):
        SourceClient(source, url, RequestBudget(limit=10, window_seconds=10))


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    ("source", "url"),
    [
        ("moco", "https://Acme.MocoApp.com"),
        ("moco", "https://acme.mocoapp.com:443/"),
        ("jira", "https://acme.atlassian.net"),
        ("notion", "https://api.notion.com"),
        ("hubspot", "https://api.hubapi.com"),
    ],
)
def test_req067_allowed_hosts_pass(source: str, url: str) -> None:
    assert validate_base_url(source, url).startswith("https://")


@pytest.mark.req("REQ-011")
def test_req011_later_readings_apply_the_quota_share() -> None:
    budget = _budget(FakeClock())
    budget.observe_remaining(100)  # allowance 50
    budget.observe_remaining(10)  # remaining dropped: 50% of 10, not 10
    assert budget._allowance == 5


@pytest.mark.req("REQ-011")
async def test_req011_throttle_deadline_reaches_the_stored_snapshot(
    router: respx.MockRouter,
) -> None:
    clock = FakeClock()
    answers = iter([httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200)])
    CallRecorder(lambda _: next(answers)).install(router)
    seen: list[BudgetSnapshot] = []

    async def store(snapshot: BudgetSnapshot) -> None:
        seen.append(snapshot)

    async with SourceClient("moco", BASE, _budget(clock), on_budget=store) as client:
        await client.get("/a")
    assert any(s.throttled_until is not None for s in seen)
    assert seen[-1].throttled_until is None


@pytest.mark.req("REQ-011")
async def test_req011_retry_after_is_clamped_to_one_window(router: respx.MockRouter) -> None:
    clock = FakeClock()
    answers = iter([httpx.Response(429, headers={"Retry-After": "999999"}), httpx.Response(200)])
    CallRecorder(lambda _: next(answers)).install(router)
    async with SourceClient("moco", BASE, _budget(clock)) as client:
        await client.get("/a")
    assert clock.sleeps == [120.0]


@pytest.mark.req("REQ-011")
def test_req011_budget_for_uses_the_configured_quota_share() -> None:
    settings = Settings(aiad_env="dev", source_quota_share=0.25)
    budget = budget_for(settings, limit=120, window_seconds=120)
    assert budget.quota_share == 0.25
    assert budget._cap == 30


T1, T2, T3 = ("-".join(("test", "token", str(n))) for n in (1, 2, 3))


def _auths(router: respx.MockRouter) -> list[str]:
    return [call.request.headers["authorization"] for call in router.calls]


@pytest.mark.req("REQ-097")
async def test_req097_a_token_near_expiry_is_refreshed_before_the_request(
    router: respx.MockRouter,
) -> None:
    router.get("/a").mock(side_effect=_ok)
    bearer = FakeBearer(T1, [T2])
    bearer.expiring = True
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        assert (await client.get("/a")).status_code == 200
    assert _auths(router) == [f"Bearer {T2}"]
    assert bearer.refused == [T1]


@pytest.mark.req("REQ-007")
async def test_req007_two_refusals_at_two_moments_lead_to_two_refreshes_and_the_run_goes_on(
    router: respx.MockRouter,
) -> None:
    route = router.get("/a")
    route.side_effect = [
        httpx.Response(401),
        httpx.Response(200, json={}),
        httpx.Response(200, json={}),
        httpx.Response(401),
        httpx.Response(200, json={}),
    ]
    bearer = FakeBearer(T1, [T2, T3])
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        statuses = [(await client.get("/a")).status_code for _ in range(3)]
    assert statuses == [200, 200, 200]
    assert bearer.refused == [T1, T2]
    assert _auths(router) == [f"Bearer {t}" for t in (T1, T2, T2, T2, T3)]


@pytest.mark.req("REQ-096")
async def test_req096_a_401_on_a_token_that_a_refresh_just_returned_ends_the_access(
    router: respx.MockRouter,
) -> None:
    router.get("/a").respond(401)
    bearer = FakeBearer(T1, [T2, T3])
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        with pytest.raises(SourceAccessEnded):
            await client.get("/a")
    assert bearer.refused == [T1]


@pytest.mark.req("REQ-096")
async def test_req096_a_401_after_a_proactive_refresh_ends_the_access(
    router: respx.MockRouter,
) -> None:
    router.get("/a").respond(401)
    bearer = FakeBearer(T1, [T2, T3])
    bearer.expiring = True
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        with pytest.raises(SourceAccessEnded):
            await client.get("/a")
    assert bearer.refused == [T1]


@pytest.mark.req("REQ-096")
async def test_req096_without_an_expiry_the_token_is_never_sent_again_before_a_401(
    router: respx.MockRouter,
) -> None:
    router.get("/a").mock(side_effect=_ok)
    bearer = FakeBearer(T1, [T2])
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        for _ in range(3):
            await client.get("/a")
    assert bearer.refused == []
    assert _auths(router) == [f"Bearer {T1}"] * 3


@pytest.mark.req("REQ-096")
async def test_req096_an_api_key_access_keeps_its_header_and_a_401_is_returned(
    router: respx.MockRouter,
) -> None:
    router.get("/a").respond(401)
    headers = {"Authorization": "Bearer test-key"}
    async with SourceClient("moco", BASE, _budget(FakeClock()), headers=headers) as client:
        assert (await client.get("/a")).status_code == 401
    assert _auths(router) == ["Bearer test-key"]


@pytest.mark.req("REQ-007")
async def test_req007_a_refresh_uses_none_of_the_429_attempts(router: respx.MockRouter) -> None:
    route = router.get("/a")
    route.side_effect = (
        [httpx.Response(429, headers={"Retry-After": "0"})] * MAX_RETRIES
        + [httpx.Response(401)]
        + [httpx.Response(200, json={})]
    )
    bearer = FakeBearer(T1, [T2])
    async with SourceClient("moco", BASE, _budget(FakeClock()), refresh_bearer=bearer) as client:
        assert (await client.get("/a")).status_code == 200
    assert route.call_count == MAX_RETRIES + 2
