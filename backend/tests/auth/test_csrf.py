from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token, token_is_valid
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app

SECRET = "test-only-csrf-secret"  # noqa: S105
ORIGIN = "https://test"
NON_ASCII = "n.é".encode("latin-1")  # Starlette decodes headers as latin-1
SID = "session-one"


async def _fake_lookup(h: bytes) -> SessionInfo | None:
    return (
        SessionInfo("code-invention", "u-1", ("management",)) if h == hash_session_id(SID) else None
    )


def _app() -> FastAPI:
    settings = Settings(
        aiad_env="dev",
        session_secret=SECRET,
        entra_redirect_uri=f"{ORIGIN}/api/auth/callback",
    )
    return create_app(settings, session_lookup=_fake_lookup)


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN)


def _state_changing_routes(app: FastAPI) -> list[tuple[str, str]]:
    # The generated schema lists every registered route, so a new route is covered automatically.
    found = []
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            if path.startswith("/api/") and method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                found.append((method.upper(), path.replace("{", "").replace("}", "")))
    return sorted(found)


@pytest.mark.req("REQ-068")
def test_req068_token_is_bound_to_the_session_and_the_secret() -> None:
    h = hash_session_id(SID)
    token = issue_token(SECRET, h)
    assert token_is_valid(SECRET, h, token)
    assert not token_is_valid(SECRET, hash_session_id("other"), token)
    assert not token_is_valid("other-secret", h, token)
    assert not token_is_valid(SECRET, h, "no-dot")
    assert not token_is_valid(SECRET, h, "")
    assert not token_is_valid(SECRET, h, "n.\u00e9")
    assert issue_token(SECRET, h) != token


@pytest.mark.req("REQ-068")
async def test_req068_every_registered_state_changing_route_rejects_a_bad_csrf_check() -> None:
    app = _app()
    routes = _state_changing_routes(app)
    assert ("POST", "/api/auth/logout") in routes
    assert ("POST", "/api/widgets/validate") in routes
    good = issue_token(SECRET, hash_session_id(SID))
    async with _client(app) as client:
        for method, path in routes:
            base = {SESSION_COOKIE: SID}
            cases: dict[str, tuple[Any, Any]] = {
                "no token": ({"Origin": ORIGIN}, base),
                "no cookie": ({"Origin": ORIGIN, CSRF_HEADER: good}, base),
                "mismatch": ({"Origin": ORIGIN, CSRF_HEADER: good}, {**base, CSRF_COOKIE: "x.y"}),
                "foreign token": (
                    {"Origin": ORIGIN, CSRF_HEADER: issue_token(SECRET, b"x" * 32)},
                    {**base, CSRF_COOKIE: issue_token(SECRET, b"x" * 32)},
                ),
                "foreign origin": (
                    {"Origin": "https://evil.example", CSRF_HEADER: good},
                    {**base, CSRF_COOKIE: good},
                ),
                "non-ascii header": (
                    {"Origin": ORIGIN, CSRF_HEADER: NON_ASCII},
                    {**base, CSRF_COOKIE: good},
                ),
                "non-ascii cookie and header": (
                    {
                        "Origin": ORIGIN,
                        CSRF_HEADER: NON_ASCII,
                        "Cookie": f"{SESSION_COOKIE}={SID}; {CSRF_COOKIE}=".encode() + NON_ASCII,
                    },
                    None,
                ),
                "no origin": ({CSRF_HEADER: good}, {**base, CSRF_COOKIE: good}),
            }
            for name, (headers, cookies) in cases.items():
                r = await client.request(method, path, headers=headers, cookies=cookies, json={})
                assert r.status_code == 403, f"{method} {path} {name}"
                assert r.headers["content-type"].startswith("application/problem+json")


@pytest.mark.req("REQ-068")
async def test_req068_valid_token_and_origin_pass_and_safe_methods_need_no_token() -> None:
    app = _app()
    token = issue_token(SECRET, hash_session_id(SID))
    async with _client(app) as client:
        ok = await client.post(
            "/api/widgets/validate",
            json={},
            headers={"Origin": ORIGIN, CSRF_HEADER: token},
            cookies={SESSION_COOKIE: SID, CSRF_COOKIE: token},
        )
        assert ok.status_code == 422  # past the CSRF check; the empty spec fails validation
        got = await client.get("/api/auth/csrf", cookies={SESSION_COOKIE: SID})
        assert got.status_code == 200


@pytest.mark.req("REQ-068")
async def test_req068_csrf_endpoint_issues_a_session_bound_token_and_needs_a_session() -> None:
    app = _app()
    async with _client(app) as client:
        assert (await client.get("/api/auth/csrf")).status_code == 401
        r = await client.get("/api/auth/csrf", cookies={SESSION_COOKIE: SID})
    token = r.json()["token"]
    assert token_is_valid(SECRET, hash_session_id(SID), token)
    assert r.headers["cache-control"] == "no-store"
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{CSRF_COOKIE}=") and "Secure" in cookie and "HttpOnly" in cookie
    assert "SameSite=strict" in cookie


@pytest.mark.req("REQ-068")
async def test_req068_a_missing_session_gets_401_before_the_csrf_check() -> None:
    async with _client(_app()) as client:
        r = await client.post("/api/widgets/validate", json={}, headers={"Origin": ORIGIN})
        assert r.status_code == 401
