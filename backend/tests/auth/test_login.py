import asyncio
import hashlib
import json
import os
import threading
import time
import uuid
from collections.abc import AsyncIterator, Mapping
from typing import Any, cast
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
import requests
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from jwt import PyJWKClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.auth.oidc import (
    AUTHORITY,
    HTTP_TIMEOUT_SECONDS,
    EntraOidc,
    LoginError,
    identity_from_claims,
    validate_id_token,
)
from aiad.auth.session import LOGIN_COOKIE, SESSION_COOKIE, Identity, read_login_state
from aiad.config import Settings
from aiad.main import create_app

TENANT, CLIENT = "tenant-synthetic", "client-synthetic"
ISSUER = f"{AUTHORITY}/{TENANT}/v2.0"
SECRET = "test-only-session-secret"  # noqa: S105
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _nonce_hash(nonce: str) -> str:
    return hashlib.sha256(nonce.encode("ascii")).hexdigest()


def _token(key: Any = KEY, **overrides: Any) -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": CLIENT,
        "iat": now,
        "exp": now + 300,
        "nonce": _nonce_hash("n-1"),  # the claim holds the digest MSAL sent to Entra
        "oid": "oid-1",
        "name": "Test User",
        "preferred_username": "test.user@example.invalid",
        "groups": ["g-mgmt"],
        **overrides,
    }
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


def _validate(token: str) -> dict[str, Any]:
    return validate_id_token(token, KEY.public_key(), issuer=ISSUER, audience=CLIENT, nonce="n-1")


@pytest.mark.req("REQ-050")
def test_req050_valid_id_token_passes_and_yields_identity() -> None:
    identity = identity_from_claims(_validate(_token()))
    assert identity == Identity("oid-1", "Test User", "test.user@example.invalid", ("g-mgmt",))


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    "token",
    [
        _token(OTHER_KEY),
        _token(iss="https://login.microsoftonline.com/other/v2.0"),
        _token(aud="someone-else"),
        _token(nonce="replayed"),
        _token(nonce=None),
        _token(exp=int(time.time()) - 600),
        _token(oid=None),
        "not-a-jwt",
    ],
    ids=["signature", "issuer", "audience", "nonce", "no-nonce", "expired", "no-oid", "garbage"],
)
def test_req050_bad_id_token_is_rejected(token: str) -> None:
    with pytest.raises(LoginError):
        _validate(token)


class FakeMsal:
    """Stands in for msal.ConfidentialClientApplication; no call leaves the process."""

    def __init__(self, result: Mapping[str, Any]) -> None:
        self.result = result

    def initiate_auth_code_flow(self, scopes: list[str], redirect_uri: str) -> dict[str, Any]:
        # Like MSAL: the flow keeps the raw nonce; only its SHA-256 digest goes to Entra.
        uri = f"{AUTHORITY}/{TENANT}/authorize?nonce={_nonce_hash('n-1')}"
        return {"auth_uri": uri, "nonce": "n-1", "state": "s"}

    def acquire_token_by_auth_code_flow(
        self, flow: dict[str, Any], params: dict[str, str]
    ) -> Mapping[str, Any]:
        if params.get("state") != flow["state"]:
            raise ValueError("state mismatch")
        return self.result


def _settings(**extra: Any) -> Settings:
    values: dict[str, Any] = {
        "aiad_env": "dev",
        "entra_tenant_id": TENANT,
        "entra_client_id": CLIENT,
        "entra_redirect_uri": "https://aiad.example.invalid/api/auth/callback",
        "entra_client_secret": "test-only-client-secret",
        "session_secret": SECRET,
        **extra,
    }
    return Settings(**values)


def _entra(result: Mapping[str, Any]) -> EntraOidc:
    oidc = EntraOidc(_settings(), key_resolver=lambda _t: KEY.public_key())
    oidc._app = cast(Any, FakeMsal(result))
    return oidc


@pytest.mark.req("REQ-050")
async def test_req050_entra_flow_starts_and_completes_with_a_fake_idp() -> None:
    oidc = _entra({"id_token": _token(), "access_token": "x", "refresh_token": "y"})
    uri, flow = oidc.start()
    assert uri.startswith(AUTHORITY)
    identity = await oidc.complete(flow, {"code": "c", "state": "s"})
    assert identity.object_id == "oid-1"


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    ("result", "params"),
    [
        ({"error": "access_denied"}, {"code": "c", "state": "s"}),
        ({}, {"code": "c", "state": "s"}),
        ({"id_token": "x"}, {"code": "c", "state": "wrong"}),
        ({"id_token": _token(nonce="other")}, {"code": "c", "state": "s"}),
    ],
    ids=["entra-error", "no-id-token", "state-mismatch", "nonce-mismatch"],
)
async def test_req050_entra_flow_rejects_bad_responses(
    result: Mapping[str, Any], params: dict[str, str]
) -> None:
    oidc = _entra(result)
    _, flow = oidc.start()
    with pytest.raises(LoginError):
        await oidc.complete(flow, params)


class FakeOidc:
    def __init__(self, groups: tuple[str, ...] = ("g-mgmt",), fail: bool = False) -> None:
        self.groups, self.fail = groups, fail

    def start(self) -> tuple[str, dict[str, Any]]:
        return f"{AUTHORITY}/{TENANT}/authorize?x=1", {"state": "s", "nonce": "n"}

    async def complete(self, flow: dict[str, Any], params: Mapping[str, str]) -> Identity:
        if self.fail:
            raise LoginError("rejected")
        return Identity(f"oid-{uuid.uuid4()}", "Test User", "t@example.invalid", self.groups)


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


async def _login_cookie(client: httpx.AsyncClient, return_to: str) -> None:
    r = await client.get("/api/auth/login", params={"returnTo": return_to})
    assert r.status_code == 302
    assert r.headers["location"].startswith(AUTHORITY)
    assert "httponly" in r.headers["set-cookie"].lower()


def _assert_login_cookie_cleared(r: httpx.Response) -> None:
    cookies = r.headers.get_list("set-cookie")
    assert any(c.startswith(f"{LOGIN_COOKIE}=") and "Max-Age=0" in c for c in cookies)


@pytest.mark.req("REQ-050")
async def test_req050_login_without_entra_settings_returns_503() -> None:
    app = create_app(Settings(aiad_env="dev"))
    async with _client(app) as client:
        assert (await client.get("/api/auth/login")).status_code == 503
        assert (await client.get("/api/auth/callback?code=c&state=s")).status_code == 503


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    "query",
    ["", "?state=s", "?code=c", "?error=access_denied&state=s"],
)
async def test_req050_callback_without_login_cookie_or_params_returns_400(query: str) -> None:
    app = create_app(_settings(), oidc=FakeOidc())
    async with _client(app) as client:
        r = await client.get(f"/api/auth/callback{query}")
        assert r.status_code == 400
        await _login_cookie(client, "/")
        r = await client.get(f"/api/auth/callback{query}")
        assert r.status_code == 400
        _assert_login_cookie_cleared(r)


@pytest.mark.req("REQ-050")
async def test_req050_callback_rejected_by_idp_returns_400_and_sets_no_session() -> None:
    app = create_app(_settings(), oidc=FakeOidc(fail=True))
    async with _client(app) as client:
        await _login_cookie(client, "/")
        r = await client.get("/api/auth/callback?code=c&state=s")
    assert r.status_code == 400
    assert SESSION_COOKIE not in r.headers.get("set-cookie", "")
    _assert_login_cookie_cleared(r)


# --- end to end with PostgreSQL: login, session cookie, tenant context -----------------------


@pytest.fixture
async def stack(migrated_url: str) -> AsyncIterator[tuple[FastAPI, AsyncEngine]]:
    admin = make_url(migrated_url)
    sync_engine = create_engine(migrated_url)
    with sync_engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO app.tenant_group_map VALUES ('code-invention', 'g-mgmt', 'management')"
                " ON CONFLICT DO NOTHING"
            )
        )
    settings = _settings(
        database_host=str(admin.host),
        database_port=admin.port or 5432,
        database_name=str(admin.database),
        aiad_app_db_password="test-only-app",  # noqa: S106
    )
    engine = create_async_engine(settings.database_url())
    app = create_app(settings, engine=engine, oidc=FakeOidc())
    yield app, engine
    with sync_engine.begin() as c:
        c.execute(text("DELETE FROM app.web_session"))
        c.execute(text("DELETE FROM app.user_account"))
        c.execute(text("DELETE FROM app.tenant_group_map WHERE group_object_id = 'g-mgmt'"))
    sync_engine.dispose()
    await engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-050")
@pytest.mark.req("REQ-068")
async def test_req050_req068_callback_sets_only_the_session_cookie_and_it_opens_the_api(
    stack: tuple[FastAPI, AsyncEngine],
) -> None:
    app, engine = stack
    async with app.router.lifespan_context(app), _client(app) as client:
        await _login_cookie(client, "/dashboards/1?x=2")
        r = await client.get("/api/auth/callback?code=c&state=s")
        assert r.status_code == 302
        assert r.headers["location"] == "/dashboards/1?x=2"
        assert r.content == b""
        cookies = r.headers.get_list("set-cookie")
        session = next(c for c in cookies if c.startswith(f"{SESSION_COOKIE}="))
        assert {"httponly", "secure", "samesite=lax", "path=/"} <= {
            p.strip().lower() for p in session.split(";")
        }
        # the only other Set-Cookie clears the login cookie
        others = [c for c in cookies if c is not session]
        assert all(c.startswith(f"{LOGIN_COOKIE}=") and "Max-Age=0" in c for c in others)
        assert "token" not in r.text.lower() and "token" not in " ".join(cookies).lower()

        ok = await client.post(
            "/api/widgets/validate", json={}, cookies={SESSION_COOKIE: _value(session)}
        )
        assert ok.status_code != 401  # a session exists; the empty spec fails validation (422)
        bad = await client.post(
            "/api/widgets/validate", json={}, cookies={SESSION_COOKIE: "forged"}
        )
        assert bad.status_code == 401

    with create_engine(os.environ["AIAD_TEST_DATABASE_URL"]).connect() as c:
        stored = c.execute(text("SELECT session_hash FROM app.web_session")).scalars().all()
    assert len(stored) == 1
    assert _value(session).encode() not in stored[0]  # only the hash is stored
    assert len(stored[0]) == 32


def _value(set_cookie: str) -> str:
    return set_cookie.split(";", 1)[0].split("=", 1)[1]


@pytest.mark.integration
@pytest.mark.req("REQ-050")
@pytest.mark.req("REQ-052")
@pytest.mark.parametrize(
    "target",
    [
        "//evil.example",
        "/\\evil.example",
        "/%2F%2Fevil.example",
        "%2F%5Cevil",
        "javascript:alert(1)",
    ],
)
async def test_req050_callback_redirects_hostile_return_to_to_root(
    stack: tuple[FastAPI, AsyncEngine], target: str
) -> None:
    app, _ = stack
    async with app.router.lifespan_context(app), _client(app) as client:
        await _login_cookie(client, target)
        r = await client.get("/api/auth/callback?code=c&state=s")
    assert r.status_code == 302
    assert r.headers["location"] == "/"


@pytest.mark.integration
@pytest.mark.req("REQ-052")
async def test_req052_user_without_aiad_group_gets_no_session_and_a_no_access_mark(
    stack: tuple[FastAPI, AsyncEngine],
) -> None:
    app, _ = stack
    async with app.router.lifespan_context(app):
        app.state.oidc = FakeOidc(groups=("g-unmapped",))
        async with _client(app) as client:
            await _login_cookie(client, "/")
            r = await client.get("/api/auth/callback?code=c&state=s")
    assert r.status_code == 302
    assert SESSION_COOKIE not in r.headers.get("set-cookie", "")
    assert "__Host-aiad_noaccess=" in r.headers.get("set-cookie", "")
    _assert_login_cookie_cleared(r)


# --- review findings on PR #64 -------------------------------------------------------------


class StubResponse:
    def __init__(self, payload: dict[str, Any], status: int = 200) -> None:
        self.status_code = status
        self.text = json.dumps(payload)
        self.headers: dict[str, str] = {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class StubHttp:
    """The http_client MSAL uses; answers like Entra from memory and records every call."""

    def __init__(self, fail: Exception | None = None) -> None:
        self.calls: list[tuple[str, str]] = []
        self.id_token = ""
        self.fail = fail

    def _answer(self, method: str, url: str) -> StubResponse:
        self.calls.append((method, url))
        if self.fail:
            raise self.fail
        base = f"{AUTHORITY}/{TENANT}"
        if "discovery/instance" in url:
            endpoint = f"{base}/v2.0/.well-known/openid-configuration"
            return StubResponse({"tenant_discovery_endpoint": endpoint})
        if "openid-configuration" in url:
            return StubResponse(
                {
                    "authorization_endpoint": f"{base}/oauth2/v2.0/authorize",
                    "token_endpoint": f"{base}/oauth2/v2.0/token",
                    "issuer": ISSUER,
                }
            )
        return StubResponse(
            {
                "token_type": "Bearer",
                "expires_in": 3600,
                "access_token": "synthetic-access",
                "refresh_token": "synthetic-refresh",
                "id_token": self.id_token,
                "client_info": "e30",
            }
        )

    def get(self, url: str, *args: Any, **kwargs: Any) -> StubResponse:
        return self._answer("GET", url)

    def post(self, url: str, *args: Any, **kwargs: Any) -> StubResponse:
        return self._answer("POST", url)

    def close(self) -> None:
        return None


def _real_msal_oidc(http: StubHttp) -> EntraOidc:
    return EntraOidc(_settings(), key_resolver=lambda _t: KEY.public_key(), http_client=http)


def _nonce_sent_to_entra(auth_uri: str) -> str:
    return parse_qs(urlparse(auth_uri).query)["nonce"][0]


@pytest.mark.req("REQ-050")
@pytest.mark.req("REQ-068")
async def test_req050_req068_real_msal_flow_accepts_the_nonce_digest_and_keeps_no_token() -> None:
    http = StubHttp()
    oidc = _real_msal_oidc(http)
    uri, flow = await asyncio.to_thread(oidc.start)
    sent = _nonce_sent_to_entra(uri)
    assert sent == _nonce_hash(flow["nonce"]) and sent != flow["nonce"]
    http.id_token = _token(nonce=sent)  # what Entra returns
    identity = await oidc.complete(flow, {"code": "c", "state": flow["state"]})
    assert identity.object_id == "oid-1"
    assert oidc._msal().token_cache._cache == {}  # no access, refresh or ID token in memory
    assert all(url.startswith(AUTHORITY) for _, url in http.calls)  # nothing left the stub


@pytest.mark.req("REQ-050")
async def test_req050_real_msal_flow_rejects_a_token_with_the_raw_nonce() -> None:
    http = StubHttp()
    oidc = _real_msal_oidc(http)
    uri, flow = await asyncio.to_thread(oidc.start)
    http.id_token = _token(nonce=flow["nonce"])
    with pytest.raises(LoginError):
        await oidc.complete(flow, {"code": "c", "state": flow["state"]})


@pytest.mark.req("REQ-050")
def test_req050_id_token_within_clock_leeway_passes_and_beyond_it_fails() -> None:
    now = int(time.time())
    assert _validate(_token(exp=now - 30))["oid"] == "oid-1"
    assert _validate(_token(iat=now + 30, nbf=now + 30))["oid"] == "oid-1"
    with pytest.raises(LoginError):
        _validate(_token(exp=now - 120))


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    "fail",
    [requests.ConnectionError("down"), requests.Timeout("slow"), ValueError("bad authority")],
    ids=["connection", "timeout", "authority"],
)
async def test_req050_msal_network_errors_become_login_errors(fail: Exception) -> None:
    oidc = _real_msal_oidc(StubHttp(fail=fail))
    with pytest.raises(LoginError):
        await asyncio.to_thread(oidc.start)
    ok = StubHttp()
    oidc = _real_msal_oidc(ok)
    uri, flow = await asyncio.to_thread(oidc.start)
    ok.id_token = _token(nonce=_nonce_sent_to_entra(uri))
    ok.fail = fail  # the token call fails
    with pytest.raises(LoginError):
        await oidc.complete(flow, {"code": "c", "state": flow["state"]})


def _unknown_kid(self: Any) -> dict[str, Any]:
    return {"keys": []}


def _fetch_error(self: Any) -> dict[str, Any]:
    raise OSError("JWKS endpoint down")


@pytest.mark.req("REQ-050")
@pytest.mark.parametrize(
    ("fetch", "id_token"),
    [
        (_fetch_error, _token()),
        (_unknown_kid, jwt.encode({"a": 1}, KEY, algorithm="RS256", headers={"kid": "nope"})),
        (_unknown_kid, "not-a-jwt"),
    ],
    ids=["fetch-error", "unknown-kid", "malformed-header"],
)
async def test_req050_jwks_lookup_failures_become_login_errors(
    monkeypatch: pytest.MonkeyPatch, fetch: Any, id_token: str
) -> None:
    monkeypatch.setattr(PyJWKClient, "fetch_data", fetch)
    oidc = EntraOidc(_settings())
    oidc._app = cast(Any, FakeMsal({"id_token": id_token}))
    _, flow = oidc.start()
    with pytest.raises(LoginError):
        await oidc.complete(flow, {"code": "c", "state": "s"})


class BrokenOidc(FakeOidc):
    def start(self) -> tuple[str, dict[str, Any]]:
        raise LoginError("metadata unavailable")


@pytest.mark.req("REQ-050")
async def test_req050_login_returns_503_when_entra_metadata_is_unavailable() -> None:
    app = create_app(_settings(), oidc=BrokenOidc())
    async with _client(app) as client:
        r = await client.get("/api/auth/login")
    assert r.status_code == 503
    assert LOGIN_COOKIE not in r.headers.get("set-cookie", "")


@pytest.mark.req("REQ-050")
async def test_req050_overlong_return_to_is_stored_as_root() -> None:
    app = create_app(_settings(), oidc=FakeOidc())
    async with _client(app) as client:
        for target, expected in (("/" + "a" * 1023, "/" + "a" * 1023), ("/" + "a" * 1024, "/")):
            r = await client.get("/api/auth/login", params={"returnTo": target})
            cookie = r.headers["set-cookie"].split(";", 1)[0].split("=", 1)[1]
            saved = read_login_state(SECRET, cookie)
            assert saved is not None and saved["return_to"] == expected


@pytest.mark.req("REQ-050")
async def test_req050_msal_client_is_built_with_a_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    class Spy(FakeMsal):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__({})
            seen.update(kwargs)

    monkeypatch.setattr("aiad.auth.oidc.msal.ConfidentialClientApplication", Spy)
    await asyncio.to_thread(EntraOidc(_settings()).start)
    assert seen["timeout"] == HTTP_TIMEOUT_SECONDS


class TimeoutOidc(FakeOidc):
    def start(self) -> tuple[str, dict[str, Any]]:
        return EntraOidc(_settings(), http_client=StubHttp(fail=requests.Timeout("slow"))).start()


@pytest.mark.req("REQ-050")
async def test_req050_login_returns_503_when_entra_times_out() -> None:
    app = create_app(_settings(), oidc=TimeoutOidc())
    async with _client(app) as client:
        r = await client.get("/api/auth/login")
    assert r.status_code == 503
    assert LOGIN_COOKIE not in r.headers.get("set-cookie", "")


@pytest.mark.req("REQ-050")
async def test_req050_login_start_runs_off_the_event_loop() -> None:
    loop_thread = threading.get_ident()
    seen: list[int] = []

    class Spy(FakeOidc):
        def start(self) -> tuple[str, dict[str, Any]]:
            seen.append(threading.get_ident())
            return super().start()

    async with _client(create_app(_settings(), oidc=Spy())) as client:
        assert (await client.get("/api/auth/login")).status_code == 302
    assert seen and seen[0] != loop_thread
