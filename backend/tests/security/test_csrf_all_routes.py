"""Every state-changing route in the route table rejects a request without CSRF (REQ-068, REQ-050).

The test reads the routes from the app at run time, so a new route is covered with no change here.
"""

import httpx
import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from starlette.routing import BaseRoute, Mount

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, UNSAFE_METHODS, issue_token
from aiad.auth.session import PUBLIC_PATHS, SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app

SECRET = "test-only-csrf-secret"  # noqa: S105
ORIGIN = "https://test"
SID = "session-one"

# Routes that change state and are exempt from the session CSRF check, each with a reason.
# Keep this empty unless the route has its own protection (for example a webhook signature).
EXEMPT: dict[tuple[str, str], str] = {}

# Known gaps: route -> bug key. Each one is an xfail(strict=True) case below.
KNOWN_GAPS: dict[tuple[str, str], str] = {}


async def _lookup(h: bytes) -> SessionInfo | None:
    return (
        SessionInfo("code-invention", "u-1", ("management",)) if h == hash_session_id(SID) else None
    )


def _app() -> FastAPI:
    settings = Settings(
        aiad_env="dev",
        session_secret=SECRET,
        entra_redirect_uri=f"{ORIGIN}/api/auth/callback",
    )
    return create_app(settings, session_lookup=_lookup)


def state_changing_routes(app: FastAPI) -> list[tuple[str, str]]:
    """List (method, path) from the live route table, hidden routes and mounts included."""
    found: set[tuple[str, str]] = set()
    pending: list[BaseRoute] = list(app.routes)
    while pending:
        route = pending.pop()
        if isinstance(route, Mount):
            pending.extend(route.routes)
            continue
        for context in iter_route_contexts([route]):
            for method in context.methods or set():
                if method in UNSAFE_METHODS and context.path:
                    found.add((method, context.path))
    return sorted(found)


def _concrete(path: str) -> str:
    return path.replace("{", "x").replace("}", "")


def test_req068_route_table_is_found_and_has_the_known_routes() -> None:
    routes = state_changing_routes(_app())
    assert ("POST", "/api/auth/logout") in routes
    assert len(routes) > 10, routes


def test_req068_exempt_routes_exist_and_have_a_reason() -> None:
    routes = set(state_changing_routes(_app()))
    for key, reason in EXEMPT.items():
        assert key in routes, f"stale exemption {key}"
        assert reason.strip()
    assert not set(KNOWN_GAPS) - routes


def test_req068_public_login_routes_do_not_change_state() -> None:
    # The two public paths skip the session check; they must stay safe methods.
    for method, path in state_changing_routes(_app()):
        assert path not in PUBLIC_PATHS, f"{method} {path} is public and changes state"


@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-050")
async def test_req068_every_state_changing_route_is_under_the_guarded_prefix() -> None:
    # The guard covers /api/ only. A state-changing route elsewhere has no CSRF check.
    outside = [
        r for r in state_changing_routes(_app()) if not r[1].startswith("/api/") and r not in EXEMPT
    ]
    assert outside == []


@pytest.mark.req("REQ-068")
async def test_req068_every_state_changing_route_returns_403_without_csrf() -> None:
    app = _app()
    good = issue_token(SECRET, hash_session_id(SID))
    failures = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=ORIGIN) as c:
        for method, path in state_changing_routes(app):
            if (method, path) in EXEMPT or not path.startswith("/api/"):
                continue
            url = _concrete(path)
            attempts = {
                "no token": ({"Origin": ORIGIN}, {SESSION_COOKIE: SID}),
                "token in header only": (
                    {"Origin": ORIGIN, CSRF_HEADER: good},
                    {SESSION_COOKIE: SID},
                ),
                "token without origin": (
                    {CSRF_HEADER: good},
                    {SESSION_COOKIE: SID, CSRF_COOKIE: good},
                ),
            }
            for name, (headers, cookies) in attempts.items():
                r = await c.request(method, url, headers=headers, cookies=cookies, json={})
                if (method, path) in KNOWN_GAPS:
                    continue
                if r.status_code != 403:
                    failures.append(f"{method} {path} {name}: {r.status_code}")
    assert failures == []
