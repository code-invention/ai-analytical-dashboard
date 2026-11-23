import hashlib
import hmac
import time
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import (
    LOGIN_FLOW_SECONDS,
    SESSION_COOKIE,
    Identity,
    _b64,
    create_login_session,
    hash_session_id,
    lookup_session,
    new_session_id,
    read_login_state,
    sign_login_state,
)
from aiad.config import Settings
from aiad.main import create_app

SECRET = "test-only-session-secret"  # noqa: S105


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


@pytest.mark.req("REQ-050")
async def test_req050_api_paths_without_a_session_return_401_and_ping_is_gone() -> None:
    app = create_app(Settings(aiad_env="dev"))
    async with _client(app) as client:
        for path in ("/api/ping", "/api/widgets/validate", "/api/auth/csrf", "/api/me"):
            r = await client.get(path)
            assert r.status_code == 401, path
            assert r.headers["content-type"].startswith("application/problem+json")
    assert "/api/ping" not in {getattr(r, "path", "") for r in app.routes}


@pytest.mark.req("REQ-050")
async def test_req050_non_api_paths_and_login_routes_skip_the_guard() -> None:
    app = create_app(Settings(aiad_env="dev"))
    async with _client(app) as client:
        # No auth router yet: login and callback pass the guard and reach the 404.
        assert (await client.get("/api/auth/login")).status_code == 404
        assert (await client.get("/api/auth/callback")).status_code == 404


@pytest.mark.req("REQ-068")
def test_req068_session_id_is_opaque_and_only_its_sha256_is_kept() -> None:
    a, b = new_session_id(), new_session_id()
    assert a != b and len(a) >= 43
    assert len(hash_session_id(a)) == 32 and a.encode() not in hash_session_id(a)


@pytest.mark.req("REQ-050")
def test_req050_login_state_cookie_is_signed_and_expires() -> None:
    value = sign_login_state(SECRET, {"flow": {"a": 1}, "return_to": "/x"})
    state = read_login_state(SECRET, value)
    assert state is not None and state["return_to"] == "/x"
    assert read_login_state("other-secret", value) is None
    assert read_login_state(SECRET, value[:-2] + "AA") is None
    assert read_login_state(SECRET, "garbage") is None
    assert read_login_state(SECRET, None) is None
    assert read_login_state(SECRET, f"{value.partition('.')[0]}.") is None


@pytest.mark.req("REQ-050")
def test_req050_login_state_cookie_is_rejected_after_its_lifetime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = time.time()
    value = sign_login_state(SECRET, {"return_to": "/x"})
    monkeypatch.setattr(time, "time", lambda: now + LOGIN_FLOW_SECONDS - 1)
    assert read_login_state(SECRET, value) is not None
    monkeypatch.setattr(time, "time", lambda: now + LOGIN_FLOW_SECONDS + 1)
    assert read_login_state(SECRET, value) is None


@pytest.mark.req("REQ-050")
def test_req050_login_state_cookie_with_bad_base64_or_json_is_rejected() -> None:
    assert read_login_state(SECRET, "a.b") is None  # incorrect padding
    assert read_login_state(SECRET, "!!!.@@@") is None
    body = b"not json"
    mac = _b64(hmac.new(SECRET.encode(), body, hashlib.sha256).digest())
    assert read_login_state(SECRET, f"{_b64(body)}.{mac}") is None  # valid MAC, bad JSON


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    admin = make_url(migrated_url)
    sync_engine = create_engine(migrated_url)
    with sync_engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO app.tenant_group_map VALUES ('code-invention', 'g-mgmt', 'management')"
                " ON CONFLICT DO NOTHING"
            )
        )
    settings = Settings(
        aiad_env="dev",
        database_host=str(admin.host),
        database_port=admin.port or 5432,
        database_name=str(admin.database),
        aiad_app_db_password="test-only-app",  # noqa: S106
    )
    eng = create_async_engine(settings.database_url())
    yield eng
    with sync_engine.begin() as c:
        c.execute(text("DELETE FROM app.web_session"))
        c.execute(text("DELETE FROM app.user_account"))
        c.execute(text("DELETE FROM app.tenant_group_map WHERE group_object_id = 'g-mgmt'"))
    sync_engine.dispose()
    await eng.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-050")
@pytest.mark.req("REQ-052")
async def test_req050_req052_created_session_opens_the_api_and_a_forged_cookie_does_not(
    engine: AsyncEngine,
) -> None:
    sid = new_session_id()
    identity = Identity("oid-1", "Test User", "t@example.invalid", ("g-mgmt",))
    info = await create_login_session(engine, identity, hash_session_id(sid), 8)
    assert info is not None and info.tenant_id == "code-invention"
    assert info.roles == ("management",)
    assert await lookup_session(engine, hash_session_id(sid)) == info
    assert await lookup_session(engine, hash_session_id("forged")) is None

    app = _app_at(engine, [datetime.now(UTC)])
    token = issue_token(SECRET, hash_session_id(sid))
    headers = {"Origin": ORIGIN, CSRF_HEADER: token}
    async with _client(app) as client:
        ok = await client.post(
            "/api/widgets/validate",
            json={},
            headers=headers,
            cookies={SESSION_COOKIE: sid, CSRF_COOKIE: token},
        )
        assert ok.status_code == 422  # past the guard; the empty spec fails validation
        bad = await client.post(
            "/api/widgets/validate", json={}, headers=headers, cookies={SESSION_COOKIE: "forged"}
        )
        assert bad.status_code == 401


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_user_without_a_mapped_group_gets_no_session(engine: AsyncEngine) -> None:
    sid = new_session_id()
    identity = Identity("oid-2", "Test User", "t@example.invalid", ("g-unmapped",))
    assert await create_login_session(engine, identity, hash_session_id(sid), 8) is None
    assert await lookup_session(engine, hash_session_id(sid)) is None


ORIGIN = "https://test"


def _app_at(engine: AsyncEngine, clock: list[datetime]) -> FastAPI:
    settings = Settings(
        aiad_env="dev",
        session_secret=SECRET,
        entra_redirect_uri=f"{ORIGIN}/api/auth/callback",
    )
    return create_app(settings, engine=engine, clock=lambda: clock[0])


async def _login(engine: AsyncEngine) -> str:
    sid = new_session_id()
    identity = Identity("oid-9", "Test User", "t@example.invalid", ("g-mgmt",))
    assert await create_login_session(engine, identity, hash_session_id(sid), 8) is not None
    return sid


async def _get_me(client: httpx.AsyncClient, sid: str) -> int:
    # /api/auth/csrf is a GET behind the guard, so it shows whether the session is still live.
    return (await client.get("/api/auth/csrf", cookies={SESSION_COOKIE: sid})).status_code


@pytest.mark.integration
@pytest.mark.req("REQ-050")
async def test_req050_logout_deletes_the_session_and_the_old_cookie_gets_401(
    engine: AsyncEngine, migrated_url: str
) -> None:
    sid = await _login(engine)
    app = _app_at(engine, [datetime.now(UTC)])
    token = issue_token(SECRET, hash_session_id(sid))
    async with _client(app) as client:
        assert await _get_me(client, sid) == 200
        r = await client.post(
            "/api/auth/logout",
            headers={"Origin": ORIGIN, CSRF_HEADER: token},
            cookies={SESSION_COOKIE: sid, CSRF_COOKIE: token},
        )
        assert r.status_code == 204
        cleared = {c.split("=")[0]: c for c in r.headers.get_list("set-cookie")}
        for name in (SESSION_COOKIE, CSRF_COOKIE):
            assert "Max-Age=0" in cleared[name] and "Secure" in cleared[name]
            assert "Path=/" in cleared[name]
        assert await _get_me(client, sid) == 401
    with create_engine(migrated_url).connect() as admin:  # superuser: sees rows despite RLS
        count = admin.scalar(
            text("SELECT count(*) FROM app.web_session WHERE session_hash = :h"),
            {"h": hash_session_id(sid)},
        )
    assert count == 0


@pytest.mark.integration
@pytest.mark.req("REQ-050")
async def test_req050_session_idle_for_61_minutes_gets_401_but_activity_keeps_it_alive(
    engine: AsyncEngine,
) -> None:
    sid = await _login(engine)
    start = datetime.now(UTC)
    clock = [start]
    async with _client(_app_at(engine, clock)) as client:
        clock[0] = start + timedelta(minutes=59)
        assert await _get_me(client, sid) == 200
        clock[0] = start + timedelta(minutes=59 + 59)  # 59 minutes after the last request
        assert await _get_me(client, sid) == 200
        clock[0] = start + timedelta(minutes=59 + 59 + 61)
        assert await _get_me(client, sid) == 401


@pytest.mark.integration
@pytest.mark.req("REQ-050")
async def test_req050_session_is_dead_after_8_hours_even_when_active(engine: AsyncEngine) -> None:
    sid = await _login(engine)
    start = datetime.now(UTC)
    clock = [start]
    async with _client(_app_at(engine, clock)) as client:
        for minutes in range(30, 8 * 60, 30):  # active every 30 minutes
            clock[0] = start + timedelta(minutes=minutes)
            assert await _get_me(client, sid) == 200, minutes
        clock[0] = start + timedelta(hours=8, minutes=1)
        assert await _get_me(client, sid) == 401
