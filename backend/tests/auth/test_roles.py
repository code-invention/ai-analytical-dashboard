import asyncio
from collections.abc import AsyncIterator, Awaitable, Mapping
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad import cli
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token, token_is_valid
from aiad.auth.session import (
    LOGIN_COOKIE,
    NO_ACCESS_COOKIE,
    SESSION_COOKIE,
    Identity,
    hash_session_id,
    sign_login_state,
)
from aiad.config import Settings
from aiad.main import create_app

SECRET = "test-only-session-secret"  # noqa: S105
MGMT_CI, ADMIN_EW = "g-mgmt-ci", "g-admin-ew"
GROUPS = (
    ("code-invention", "management", MGMT_CI),
    ("ew-tec", "admin", ADMIN_EW),
)
Env = tuple[httpx.AsyncClient, "FakeIdp", Settings]


class FakeIdp:
    """Returns the identity the test sets; the real token check has its own tests."""

    def __init__(self) -> None:
        self.identity = Identity("oid-1", "Test User", "t@example.invalid", ())

    def start(self) -> tuple[str, dict[str, Any]]:
        return "https://idp.invalid/auth", {}

    async def complete(self, flow: dict[str, Any], params: Mapping[str, str]) -> Identity:
        return self.identity


def _settings(admin_url: str) -> Settings:
    admin = make_url(admin_url)
    return Settings(
        aiad_env="dev",
        database_host=str(admin.host),
        database_port=admin.port or 5432,
        database_name=str(admin.database),
        aiad_app_db_password="test-only-app",  # noqa: S106
        aiad_owner_db_password="test-only-owner",  # noqa: S106
        entra_tenant_id="t",
        entra_client_id="c",
        entra_redirect_uri="https://test/api/auth/callback",
        entra_client_secret="s",  # noqa: S106
        session_secret=SECRET,
    )


@pytest.fixture
async def env(migrated_url: str) -> AsyncIterator[Env]:
    sync_engine = create_engine(migrated_url)
    with sync_engine.begin() as c:
        for tenant, role, group in GROUPS:
            c.execute(
                text("INSERT INTO app.tenant_group_map VALUES (:t, :g, :r) ON CONFLICT DO NOTHING"),
                {"t": tenant, "g": group, "r": role},
            )
    settings = _settings(migrated_url)
    engine: AsyncEngine = create_async_engine(settings.database_url())
    idp = FakeIdp()
    app = create_app(settings, engine=engine, oidc=idp)
    app.state.engine = engine  # ASGITransport does not run the lifespan
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        yield client, idp, settings
    with sync_engine.begin() as c:
        c.execute(text("DELETE FROM app.web_session"))
        c.execute(text("DELETE FROM app.user_account"))
        c.execute(text("DELETE FROM app.tenant_group_map WHERE group_object_id LIKE 'g-%'"))
    sync_engine.dispose()
    await engine.dispose()


def _switch(client: httpx.AsyncClient, sid: str, body: dict[str, str]) -> Awaitable[httpx.Response]:
    token = issue_token(SECRET, hash_session_id(sid))
    return client.put(
        "/api/me/active-tenant",
        json=body,
        headers={"Origin": "https://test", CSRF_HEADER: token},
        cookies={SESSION_COOKIE: sid, CSRF_COOKIE: token},
    )


async def _login(client: httpx.AsyncClient, idp: FakeIdp, *groups: str) -> str:
    idp.identity = Identity("oid-1", "Test User", "t@example.invalid", groups)
    login = sign_login_state(SECRET, {"flow": {}, "return_to": "/"})
    r = await client.get("/api/auth/callback?code=c&state=s", cookies={LOGIN_COOKIE: login})
    return r.cookies.get(SESSION_COOKIE) or ""  # empty: no session


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_management_member_sees_management_in_code_invention_only(env: Env) -> None:
    client, idp, _ = env
    sid = await _login(client, idp, MGMT_CI)
    me = (await client.get("/api/me", cookies={SESSION_COOKIE: sid})).json()
    ci = {"id": "code-invention", "name": "Code Invention"}
    assert me["activeTenant"] == ci
    assert me["roles"] == ["management"]
    assert me["tenants"] == [{**ci, "roles": ["management"]}]
    assert me["name"] == "Test User"


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_user_in_no_aiad_group_gets_access_none_and_no_data(env: Env) -> None:
    client, idp, _ = env
    idp.identity = Identity("oid-1", "Test User", "t@example.invalid", ("g-unmapped",))
    login = sign_login_state(SECRET, {"flow": {}, "return_to": "/home"})
    r = await client.get("/api/auth/callback?code=c&state=s", cookies={LOGIN_COOKIE: login})
    assert r.status_code == 302 and r.headers["location"] == "/home"  # no loop back to Entra
    assert SESSION_COOKIE not in r.headers.get("set-cookie", "")
    mark = r.cookies.get(NO_ACCESS_COOKIE)
    assert mark
    client.cookies.clear()  # the jar keeps cookies; each call below sends only what it names
    me = await client.get("/api/me", cookies={NO_ACCESS_COOKIE: mark})
    assert me.status_code == 200 and me.json() == {"access": "none"}
    data = await client.post("/api/widgets/validate", json={}, cookies={NO_ACCESS_COOKIE: mark})
    assert data.status_code == 403
    assert (await client.get("/api/me")).status_code == 401  # signed out stays 401
    forged = await client.get("/api/me", cookies={NO_ACCESS_COOKIE: mark[:-2] + "AA"})
    assert forged.status_code == 401


@pytest.mark.integration
@pytest.mark.req("REQ-051")
async def test_req051_switch_issues_a_csrf_token_bound_to_the_new_session(env: Env) -> None:
    client, idp, _ = env
    old = await _login(client, idp, MGMT_CI, ADMIN_EW)
    r = await _switch(client, old, {"tenantId": "ew-tec"})
    new = r.cookies.get(SESSION_COOKIE) or ""
    token = r.json()["csrfToken"]
    assert r.cookies.get(CSRF_COOKIE) == token
    assert token_is_valid(SECRET, hash_session_id(new), token)
    assert not token_is_valid(SECRET, hash_session_id(old), token)
    again = await _switch(client, new, {"tenantId": "code-invention"})  # the token was not stale
    assert again.status_code == 200


@pytest.mark.integration
@pytest.mark.req("REQ-051")
async def test_req051_switch_rotates_the_session_and_changes_the_active_tenant(env: Env) -> None:
    client, idp, _ = env
    old = await _login(client, idp, MGMT_CI, ADMIN_EW)
    before = (await client.get("/api/me", cookies={SESSION_COOKIE: old})).json()
    assert before["activeTenant"]["id"] == "code-invention"
    assert [t["id"] for t in before["tenants"]] == ["code-invention", "ew-tec"]

    r = await _switch(client, old, {"tenantId": "ew-tec"})
    assert r.status_code == 200
    new = r.cookies.get(SESSION_COOKIE)
    assert new and new != old
    assert r.json()["activeTenant"]["id"] == "ew-tec" and r.json()["roles"] == ["admin"]
    assert (await client.get("/api/me", cookies={SESSION_COOKIE: old})).status_code == 401
    after = (await client.get("/api/me", cookies={SESSION_COOKIE: new})).json()
    assert after["activeTenant"]["id"] == "ew-tec"


@pytest.mark.integration
@pytest.mark.req("REQ-051")
@pytest.mark.parametrize("target", ["futurebrains", "no-such-tenant"])
async def test_req051_switch_to_a_tenant_without_a_role_is_403_and_keeps_the_session(
    env: Env, target: str
) -> None:
    client, idp, _ = env
    sid = await _login(client, idp, MGMT_CI)
    r = await _switch(client, sid, {"tenantId": target})
    assert r.status_code == 403
    assert (await client.get("/api/me", cookies={SESSION_COOKIE: sid})).status_code == 200
    bad = await _switch(client, sid, {})
    assert bad.status_code == 422


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_group_removed_in_entra_removes_the_role_at_the_next_login(env: Env) -> None:
    client, idp, _ = env
    await _login(client, idp, MGMT_CI, ADMIN_EW)
    sid = await _login(client, idp, MGMT_CI)  # the Admin group of EW-Tec is gone
    me = (await client.get("/api/me", cookies={SESSION_COOKIE: sid})).json()
    assert [t["id"] for t in me["tenants"]] == ["code-invention"]
    gone = await _switch(client, sid, {"tenantId": "ew-tec"})
    assert gone.status_code == 403
    assert await _login(client, idp, "g-unmapped") == ""  # every group gone: no access


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_cli_maps_a_group_through_the_owner_role_and_login_uses_it(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, idp, settings = env
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert await cli._tenant_groups_set("futurebrains", "management", "g-new") == 0
    assert await cli._tenant_groups_set("futurebrains", "management", "g-new") == 0  # idempotent
    sid = await _login(client, idp, "g-new")
    me = (await client.get("/api/me", cookies={SESSION_COOKIE: sid})).json()
    assert me["activeTenant"]["id"] == "futurebrains"
    assert await cli._tenant_groups_set("no-such-tenant", "admin", "g-x") == 1


@pytest.mark.req("REQ-052")
def test_req052_cli_rejects_an_unknown_role_and_an_empty_group() -> None:
    with pytest.raises(SystemExit):
        cli.main(["tenant-groups", "set", "code-invention", "owner", "g-1"])
    with pytest.raises(SystemExit):
        cli.main(["tenant-groups", "set", "code-invention", "admin", " "])


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_session_of_a_user_removed_from_all_groups_is_ended_at_the_next_login(
    env: Env,
) -> None:
    client, idp, _ = env
    old = await _login(client, idp, MGMT_CI)
    assert (await client.get("/api/me", cookies={SESSION_COOKIE: old})).status_code == 200
    assert await _login(client, idp, "g-unmapped") == ""
    client.cookies.clear()  # drop the no-access mark of that login
    assert (await client.get("/api/me", cookies={SESSION_COOKIE: old})).status_code == 401


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_active_tenant_that_lost_its_roles_gives_401_not_500(env: Env) -> None:
    client, idp, _ = env
    device_a = await _login(client, idp, MGMT_CI, ADMIN_EW)
    await _login(client, idp, ADMIN_EW)  # device B: Code Invention group is gone
    assert (await client.get("/api/me", cookies={SESSION_COOKIE: device_a})).status_code == 401


@pytest.mark.integration
@pytest.mark.req("REQ-051")
async def test_req051_two_switches_with_one_cookie_leave_one_live_session(env: Env) -> None:
    client, idp, _ = env
    old = await _login(client, idp, MGMT_CI, ADMIN_EW)
    results = await asyncio.gather(
        *(_switch(client, old, {"tenantId": "ew-tec"}) for _ in range(2))
    )
    codes = sorted(r.status_code for r in results)
    assert codes[0] == 200 and codes[1] in (401, 403)  # one winner; the loser is refused


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_cli_re_raises_errors_other_than_an_unknown_tenant(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, settings = env
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    with pytest.raises(IntegrityError):
        await cli._tenant_groups_set("code-invention", "bogus-role", "g-x")
