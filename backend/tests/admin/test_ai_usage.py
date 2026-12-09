"""AI usage per day and month with the share of the caps (REQ-059, REQ-060). Needs PostgreSQL 16."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

A, B = "usage-one", "usage-two"
URL = "/api/admin/ai-usage"
_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for tenant in (A, B):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', false) ON CONFLICT DO NOTHING"
                ),
                {"t": tenant},
            )
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'usage-%'"))
        conn.execute(text("DELETE FROM app.ai_cap WHERE tenant_id LIKE 'usage-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'usage-%'"))
    engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str, owner: Engine) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


def add(
    owner: Engine, tenant: str, ago_days: int, tokens: int, cost: str, step: str = "model_call"
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tokens_in,"
                " tokens_out, cost_usd, status, occurred_at) VALUES (:t, 'u-1', :step,"
                " :tokens, 0, :cost, 'ok', date_trunc('day', now() AT TIME ZONE 'UTC')"
                " AT TIME ZONE 'UTC' - make_interval(days => :ago) + interval '1 hour')"
            ),
            {"t": tenant, "step": step, "tokens": tokens, "cost": cost, "ago": ago_days},
        )


def _client(engine: AsyncEngine, roles: tuple[str, ...] = ("admin",)) -> httpx.AsyncClient:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(A, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app: FastAPI = create_app(settings, engine=engine, session_lookup=lookup)
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


@pytest.mark.req("REQ-059")
async def test_req059_day_totals_sum_tokens_and_cost_per_day_for_the_tenant_only(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, A, 0, 100, "0.5")
    add(owner, A, 0, 20, "0.25")
    add(owner, A, 2, 7, "1")
    add(owner, B, 0, 9999, "99")  # another tenant
    add(owner, A, 0, 5000, "50", step="admin_change")  # no AI usage
    add(owner, A, 45, 1, "1")  # outside the 30 days
    async with _client(app_engine) as client:
        body = (await client.get(URL, params={"granularity": "day"})).json()
    today = datetime.now(UTC).date()
    assert body["granularity"] == "day"
    assert [(b["tokens"], b["costUsd"]) for b in body["buckets"]] == [(7, 1.0), (120, 0.75)]
    assert body["buckets"][-1]["date"] == today.isoformat()


@pytest.mark.req("REQ-059")
async def test_req059_month_totals_group_by_utc_month(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, A, 0, 10, "1")
    add(owner, A, 70, 5, "2")
    async with _client(app_engine) as client:
        body = (await client.get(URL, params={"granularity": "month"})).json()
    assert body["granularity"] == "month"
    assert [b["tokens"] for b in body["buckets"]] == [5, 10]
    assert all(b["date"].endswith("-01") for b in body["buckets"])


@pytest.mark.req("REQ-059")
@pytest.mark.req("REQ-060")
async def test_req060_usage_shows_as_a_share_of_each_cap(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, A, 0, 250, "2")
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.ai_cap (tenant_id, monthly_token_cap, monthly_cost_cap_usd)"
                " VALUES (:t, 1000, 8)"
            ),
            {"t": A},
        )
    async with _client(app_engine) as client:
        month = (await client.get(URL)).json()["monthToDate"]
    assert (month["tokens"], month["costUsd"]) == (250, 2.0)
    assert (month["shareOfTokenCap"], month["shareOfCostCap"]) == (0.25, 0.25)
    assert (month["monthlyTokenCap"], month["monthlyCostCapUsd"]) == (1000, 8.0)


@pytest.mark.req("REQ-060")
async def test_req060_no_cap_gives_null_shares(app_engine: AsyncEngine, owner: Engine) -> None:
    add(owner, A, 0, 10, "1")
    async with _client(app_engine) as client:
        month = (await client.get(URL)).json()["monthToDate"]
    assert month["shareOfTokenCap"] is None
    assert month["shareOfCostCap"] is None


@pytest.mark.req("REQ-059")
async def test_req059_bad_granularity_is_422_and_non_admin_is_403(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    async with _client(app_engine) as client:
        assert (await client.get(URL, params={"granularity": "year"})).status_code == 422
    async with _client(app_engine, roles=("management",)) as client:
        assert (await client.get(URL)).status_code == 403
