"""Audit log review API with the OQ-05 content rules (REQ-056, REQ-055). Needs PostgreSQL 16."""

from collections.abc import AsyncIterator, Iterator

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

A, B = "review-one", "review-two"
URL = "/api/admin/audit"
QUESTION = "synthetic question about revenue"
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
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'review-%'"))
        conn.execute(text("DELETE FROM app.user_account WHERE tenant_id LIKE 'review-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'review-%'"))
    engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str, owner: Engine) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


def add(
    owner: Engine,
    tenant: str = A,
    user: str = "u-1",
    tool: str | None = None,
    hour: int = 1,
    summary: str = QUESTION,
    step: str = "question",
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tool_name,"
                " input_summary, tokens_in, tokens_out, cost_usd, duration_ms, status,"
                " occurred_at) VALUES (:t, :u, :step, :tool, :summary, 10, 5, 0.5, 120, 'ok',"
                " timestamptz '2026-03-01 00:00+00' + make_interval(hours => :hour))"
            ),
            {"t": tenant, "u": user, "step": step, "tool": tool, "summary": summary, "hour": hour},
        )


ADA = "00000000-0000-4000-8000-0000000000a1"
BOB = "00000000-0000-4000-8000-0000000000b1"


def account(owner: Engine, user_id: str, name: str, tenant: str = A) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.user_account"
                " (user_id, tenant_id, entra_object_id, display_name, email, roles)"
                " VALUES (CAST(:u AS uuid), :t, :e, :n, 'synthetic@example.test', '{admin}')"
            ),
            {"u": user_id, "e": user_id, "t": tenant, "n": name},
        )


def _client(engine: AsyncEngine, roles: tuple[str, ...], tenant: str = A) -> httpx.AsyncClient:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-9", roles)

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


@pytest.mark.req("REQ-056")
async def test_req056_admin_without_management_gets_metadata_only(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, tool="run_sql", summary="SELECT secret_column FROM synthetic")
    async with _client(app_engine, ("admin",)) as client:
        response = await client.get(URL)
    item = response.json()["items"][0]
    assert item["content"] is None
    assert item["userId"] == "u-1"
    assert (item["tokensIn"], item["tokensOut"], item["costUsd"]) == (10, 5, 0.5)
    assert (item["durationMs"], item["status"], item["tool"]) == (120, "ok", "run_sql")
    assert "SELECT" not in response.text
    assert QUESTION not in response.text


@pytest.mark.req("REQ-056")
@pytest.mark.parametrize("roles", [("management",), ("admin", "management")])
async def test_req056_management_gets_the_stored_content(
    app_engine: AsyncEngine, owner: Engine, roles: tuple[str, ...]
) -> None:
    add(owner)
    async with _client(app_engine, roles) as client:
        body = (await client.get(URL)).json()
    assert body["items"][0]["content"] == QUESTION


@pytest.mark.req("REQ-056")
@pytest.mark.req("REQ-055")
async def test_req056_other_tenant_rows_never_show_for_either_role(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, tenant=B, summary="other tenant text")
    for roles in (("admin",), ("management",)):
        async with _client(app_engine, roles) as client:
            response = await client.get(URL)
        assert response.json() == {"items": [], "nextCursor": None}
    async with _client(app_engine, ("management",), tenant=B) as client:
        assert len((await client.get(URL)).json()["items"]) == 1


@pytest.mark.req("REQ-056")
async def test_req056_no_role_is_403_and_no_content_leaks(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner)
    async with _client(app_engine, ()) as client:
        response = await client.get(URL)
    assert response.status_code == 403
    assert QUESTION not in response.text


@pytest.mark.req("REQ-056")
async def test_req056_filters_by_user_tool_and_date_range(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, user="u-1", tool="run_sql", hour=1)
    add(owner, user="u-2", tool="run_sql", hour=5)
    add(owner, user="u-2", tool="search", hour=9)
    async with _client(app_engine, ("admin",)) as client:

        async def users(**params: str) -> list[str]:
            body = (await client.get(URL, params=params)).json()
            return [f"{i['userId']}/{i['tool']}" for i in body["items"]]

        assert await users(userId="u-2") == ["u-2/search", "u-2/run_sql"]
        assert await users(tool="run_sql") == ["u-2/run_sql", "u-1/run_sql"]
        assert await users(userId="u-2", tool="search") == ["u-2/search"]
        assert await users(**{"from": "2026-03-01T03:00:00Z", "to": "2026-03-01T06:00:00Z"}) == [
            "u-2/run_sql"
        ]


@pytest.mark.req("REQ-056")
async def test_req056_a_filter_cannot_widen_the_scope(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, tenant=B, user="u-1", tool="run_sql")
    async with _client(app_engine, ("management",)) as client:
        for params in (
            {"userId": "u-1"},
            {"tool": "run_sql"},
            {"userId": "u-1' OR tenant_id = '" + B},
            {"tenant_id": B, "tenantId": B, "roles": "management"},
        ):
            assert (await client.get(URL, params=params)).json()["items"] == []
    async with _client(app_engine, ("admin",)) as client:
        body = (await client.get(URL, params={"roles": "management"})).json()
    assert all(i["content"] is None for i in body["items"])


@pytest.mark.req("REQ-056")
async def test_req056_paging_walks_every_row_once_newest_first(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    for hour in range(5):
        add(owner, hour=hour)
    async with _client(app_engine, ("admin",)) as client:
        seen: list[str] = []
        cursor: str | None = None
        for _ in range(3):
            params = {"limit": "2", **({"cursor": cursor} if cursor else {})}
            body = (await client.get(URL, params=params)).json()
            seen += [i["at"] for i in body["items"]]
            cursor = body["nextCursor"]
        assert cursor is None
    assert len(seen) == 5
    assert seen == sorted(seen, reverse=True)
    assert len(set(seen)) == 5


@pytest.mark.req("REQ-056")
@pytest.mark.parametrize(
    "params",
    [
        {"limit": "0"},
        {"limit": "201"},
        {"cursor": "not-a-cursor"},
        {"from": "2026-03-01T00:00:00"},
        {"to": "yesterday"},
    ],
)
async def test_req056_bad_input_is_422(
    app_engine: AsyncEngine, owner: Engine, params: dict[str, str]
) -> None:
    async with _client(app_engine, ("admin",)) as client:
        assert (await client.get(URL, params=params)).status_code == 422


@pytest.mark.req("REQ-055")
async def test_req055_admin_change_rows_are_listed_and_their_detail_is_management_only(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, step="admin_change", tool="connector.paused", summary="source=synthetic")
    async with _client(app_engine, ("admin",)) as client:
        item = (await client.get(URL)).json()["items"][0]
    assert (item["step"], item["tool"], item["content"]) == (
        "admin_change",
        "connector.paused",
        None,
    )


@pytest.mark.req("REQ-056")
async def test_req056_an_entry_shows_the_name_of_its_user_from_the_same_tenant_only(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    account(owner, ADA, "Ada Example")
    account(owner, BOB, "Bob Other", tenant=B)
    add(owner, user=ADA, hour=3)
    add(owner, user=BOB, hour=2)
    add(owner, user="u-1", hour=1)
    async with _client(app_engine, ("admin",)) as client:
        response = await client.get(URL)
    names = [(i["userId"], i["userName"]) for i in response.json()["items"]]
    assert names == [(ADA, "Ada Example"), (BOB, None), ("u-1", None)]
    assert "Bob Other" not in response.text
    assert "synthetic@example.test" not in response.text


@pytest.mark.req("REQ-056")
async def test_req056_filters_by_step_and_refuses_an_unknown_step(
    app_engine: AsyncEngine, owner: Engine
) -> None:
    add(owner, step="question", hour=1)
    add(owner, step="tool_call", tool="search", hour=2)
    add(owner, step="admin_change", tool="connector.paused", hour=3)
    async with _client(app_engine, ("admin",)) as client:

        async def steps(**params: str) -> list[str]:
            body = (await client.get(URL, params=params)).json()
            return [i["step"] for i in body["items"]]

        assert await steps(step="admin_change") == ["admin_change"]
        assert await steps(step="tool_call", tool="search") == ["tool_call"]
        assert await steps(step="question", tool="search") == []
        assert (await client.get(URL, params={"step": "everything"})).status_code == 422


@pytest.mark.req("REQ-056")
@pytest.mark.parametrize("roles", [("admin",), ("management",)])
async def test_req056_filter_values_hold_the_users_and_tools_of_the_tenant_only(
    app_engine: AsyncEngine, owner: Engine, roles: tuple[str, ...]
) -> None:
    account(owner, ADA, "Ada Example")
    account(owner, BOB, "Bob Other", tenant=B)
    add(owner, user=ADA, step="tool_call", tool="search", hour=1)
    add(owner, user=ADA, step="tool_call", tool="search", hour=2)
    add(owner, user="u-1", step="admin_change", tool="connector.paused", hour=3)
    add(owner, user="u-1", step="question", hour=4)
    add(owner, tenant=B, user=BOB, step="tool_call", tool="other_tool")
    async with _client(app_engine, roles) as client:
        response = await client.get(f"{URL}/filters")
    assert response.json() == {
        "users": [{"id": ADA, "name": "Ada Example"}, {"id": "u-1", "name": None}],
        "tools": [
            {"step": "admin_change", "name": "connector.paused"},
            {"step": "tool_call", "name": "search"},
        ],
    }
    async with _client(app_engine, ()) as client:
        assert (await client.get(f"{URL}/filters")).status_code == 403
