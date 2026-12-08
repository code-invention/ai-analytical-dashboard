"""Monthly AI caps: guard node, caps API and 429 (REQ-060, REQ-081). PostgreSQL 16 needed."""

from collections.abc import AsyncIterator, Iterator
from decimal import Decimal

import httpx
import pytest
from fastapi import FastAPI
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from agent.test_graph import get_metric, model
from aiad.agent.graph import ask, build_graph
from aiad.agent.guard import CAP_MESSAGE, CapGuard, CapReachedError, CapStatus
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.context import TenantContext, tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

A, B = "cap-one", "cap-two"
URL = "/api/admin/ai-caps"
_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}


def ctx(tenant: str = A, roles: tuple[str, ...] = ("admin",)) -> TenantContext:
    return TenantContext(tenant, "u-1", roles)


# --- no database ---


@pytest.mark.req("REQ-060")
def test_req060_status_blocks_at_a_cap_and_warns_from_80_percent() -> None:
    def status(tokens: int, cost: str, token_cap: int | None, cost_cap: str | None) -> CapStatus:
        return CapStatus(tokens, Decimal(cost), token_cap, Decimal(cost_cap) if cost_cap else None)

    assert not status(10**9, "999", None, None).blocked  # no cap, no limit
    assert not status(79, "0", 100, None).warning
    assert status(80, "0", 100, None).warning
    assert not status(80, "0", 100, None).blocked
    assert status(100, "0", 100, None).blocked
    assert not status(100, "0", 100, None).warning
    assert status(1, "10", 1000, "10").blocked  # the cost cap alone is enough
    assert status(1, "8", 1000, "10").warning


# --- with a database ---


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
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'cap-%'"))
        conn.execute(text("DELETE FROM app.ai_cap WHERE tenant_id LIKE 'cap-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'cap-%'"))
    engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str, owner: Engine) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


def usage(owner: Engine, tenant: str, tokens: int, cost: str, last_month: bool = False) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tokens_in,"
                " tokens_out, cost_usd, status, occurred_at) VALUES (:t, 'u-1', 'model_call',"
                " :tokens, 0, :cost, 'ok', now() - make_interval(days => :ago))"
            ),
            {"t": tenant, "tokens": tokens, "cost": cost, "ago": 40 if last_month else 0},
        )


def set_caps(owner: Engine, tenant: str, tokens: int | None, cost: str | None) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.ai_cap (tenant_id, monthly_token_cap, monthly_cost_cap_usd)"
                " VALUES (:t, :tokens, :cost) ON CONFLICT (tenant_id) DO UPDATE"
                " SET monthly_token_cap = :tokens, monthly_cost_cap_usd = :cost"
            ),
            {"t": tenant, "tokens": tokens, "cost": cost},
        )


def _app(engine: AsyncEngine, tenant: str = A, roles: tuple[str, ...] = ("admin",)) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)

    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


@pytest.mark.integration
@pytest.mark.req("REQ-060")
@pytest.mark.req("REQ-081")
async def test_req060_req081_tenant_at_its_cap_gets_a_refusal_and_the_provider_no_call(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    set_caps(owner, A, 1000, None)
    usage(owner, A, 1000, "0.5")
    provider = model(AIMessage("never"))
    check = CapGuard(app_engine).guard_check(ctx(roles=("management",)))
    graph = build_graph(provider, [get_metric], InMemorySaver(), guard_check=check)
    assert await ask(graph, "q", "t1") == CAP_MESSAGE
    assert provider.calls == 0


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_tenant_under_its_cap_reaches_the_provider(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    set_caps(owner, A, 1000, "10")
    usage(owner, A, 999, "9.99")
    provider = model(AIMessage("answer"))
    check = CapGuard(app_engine).guard_check(ctx())
    graph = build_graph(provider, [get_metric], InMemorySaver(), guard_check=check)
    assert await ask(graph, "q", "t1") == "answer"
    assert provider.calls == 1


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_cost_cap_alone_blocks_and_other_tenants_and_months_do_not_count(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    set_caps(owner, A, 10**9, "5")
    usage(owner, A, 10, "2")
    usage(owner, B, 10**6, "900")  # another tenant
    usage(owner, A, 10**6, "900", last_month=True)
    assert (await CapGuard(app_engine).status(ctx())).cost_usd == Decimal("2")
    usage(owner, A, 10, "3")
    with pytest.raises(CapReachedError, match="monthly AI limit"):
        await CapGuard(app_engine).ensure_under_cap(ctx())


@pytest.mark.integration
@pytest.mark.req("REQ-055")
async def test_req055_admin_change_rows_do_not_count_as_ai_usage(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    usage(owner, A, 50, "1")
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tool_name,"
                " tokens_in, cost_usd, status) VALUES (:t, 'u-1', 'admin_change',"
                " 'connector.access_saved', 700, 7, 'ok')"
            ),
            {"t": A},
        )
    status = await CapGuard(app_engine).status(ctx())
    assert (status.tokens, status.cost_usd) == (50, Decimal("1"))


@pytest.mark.integration
@pytest.mark.req("REQ-081")
async def test_req081_usage_is_cached_for_one_minute_but_a_new_cap_applies_at_once(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    now = [0.0]
    guard = CapGuard(app_engine, clock=lambda: now[0])
    set_caps(owner, A, 100, None)
    usage(owner, A, 50, "0")
    assert (await guard.status(ctx())).tokens == 50
    usage(owner, A, 60, "0")
    now[0] = 30
    assert (await guard.status(ctx())).tokens == 50  # cached
    set_caps(owner, A, 40, None)
    assert (await guard.status(ctx())).blocked  # the cap is not cached
    now[0] = 61
    assert (await guard.status(ctx())).tokens == 110


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_admin_saves_caps_reads_them_and_clears_them(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    usage(owner, A, 500, "1")
    async with _client(_app(app_engine)) as client:
        saved = await client.put(URL, json={"monthlyTokenCap": 400, "monthlyCostCapUsd": 20.5})
        read = (await client.get(URL)).json()
        cleared = await client.put(URL, json={})
    assert saved.json() == {"monthlyTokenCap": 400, "monthlyCostCapUsd": 20.5}
    assert read["monthlyTokenCap"] == 400
    assert read["monthToDateTokens"] == 500
    assert cleared.json() == {"monthlyTokenCap": None, "monthlyCostCapUsd": None}


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_admin_sees_a_warning_flag_at_80_percent(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    set_caps(owner, A, 1000, None)
    usage(owner, A, 800, "0")
    async with _client(_app(app_engine)) as client:
        body = (await client.get(URL)).json()
    assert body["warning"] is True


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_only_admin_changes_caps_and_bad_values_are_refused(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    async with _client(_app(app_engine, roles=("management",))) as client:
        assert (await client.get(URL)).status_code == 403
        assert (await client.put(URL, json={"monthlyTokenCap": 5})).status_code == 403
    async with _client(_app(app_engine)) as client:
        for bad in ({"monthlyTokenCap": 0}, {"monthlyCostCapUsd": -1}, {"extra": 1}):
            assert (await client.put(URL, json=bad)).status_code == 422


def stored(owner: Engine, tenant: str) -> int | None:
    with owner.begin() as conn:
        row = conn.execute(
            text("SELECT monthly_token_cap FROM app.ai_cap WHERE tenant_id = :t"), {"t": tenant}
        ).first()
    return None if row is None else row[0]


@pytest.mark.integration
@pytest.mark.req("REQ-060")
@pytest.mark.parametrize(
    ("roles", "tenant"), [(("management",), A), (("admin",), B)], ids=["non-admin", "cross-tenant"]
)
async def test_req060_rls_refuses_an_insert_for_a_tenant_without_a_row(
    app_engine: AsyncEngine, owner: Engine, roles: tuple[str, ...], tenant: str
) -> None:
    insert = text("INSERT INTO app.ai_cap (tenant_id, monthly_token_cap) VALUES (:t, 5)")
    with pytest.raises(DBAPIError) as raised:
        async with tenant_session(app_engine, ctx(roles=roles)) as session:
            await session.execute(insert, {"t": tenant})
    assert getattr(raised.value.orig, "sqlstate", None) == "42501"
    assert stored(owner, tenant) is None


@pytest.mark.integration
@pytest.mark.req("REQ-060")
async def test_req060_rls_blocks_non_admin_and_cross_tenant_updates_and_hides_other_rows(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    set_caps(owner, A, 100, None)
    set_caps(owner, B, 7, None)
    update = text("UPDATE app.ai_cap SET monthly_token_cap = 999")
    try:
        async with tenant_session(app_engine, ctx(roles=("management",))) as session:
            await session.execute(update)  # a blocked UPDATE changes no rows, without an error
    except DBAPIError as exc:
        assert getattr(exc.orig, "sqlstate", None) == "42501"
    assert stored(owner, A) == 100
    async with tenant_session(app_engine, ctx(roles=("admin",))) as session:
        changed = await session.execute(
            text("UPDATE app.ai_cap SET monthly_token_cap = 999 WHERE tenant_id = :t RETURNING 1"),
            {"t": B},
        )
        visible = (await session.execute(text("SELECT tenant_id FROM app.ai_cap"))).all()
    assert changed.all() == []
    assert stored(owner, B) == 7
    assert [r[0] for r in visible] == [A]  # B's cap is invisible


@pytest.mark.integration
@pytest.mark.req("REQ-081")
async def test_req081_cache_is_skipped_at_80_percent_so_the_cap_is_hit_at_once(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    guard = CapGuard(app_engine, clock=lambda: 0.0)
    set_caps(owner, A, 100, None)
    usage(owner, A, 85, "0")
    assert (await guard.status(ctx())).warning
    usage(owner, A, 20, "0")  # within the minute: a stale read would show 85
    assert (await guard.status(ctx())).blocked
