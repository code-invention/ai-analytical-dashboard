"""Every state-changing route in the route table rejects a request without CSRF (REQ-068, REQ-050).

The test reads the routes from the app at run time, so a new route is covered with no change here.
"""

import httpx
import pytest
from _pytest.mark.structures import ParameterSet
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from starlette.routing import BaseRoute, Mount

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, UNSAFE_METHODS, issue_token
from aiad.auth.roles import Role
from aiad.auth.session import PUBLIC_PATHS, SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app

SECRET = "test-only-csrf-secret"  # noqa: S105
ORIGIN = "https://test"
SID = "session-one"

# Routes that change state and are exempt from the session CSRF check, each with a reason.
# Keep this empty unless the route has its own protection (for example a webhook signature).
EXEMPT: dict[tuple[str, str], str] = {}

# Known gaps: route -> bug key. Each runs as a strict xfail case below; a fixed gap fails the run.
KNOWN_GAPS: dict[tuple[str, str], str] = {}

# The messages csrf_violation returns. A role-guard 403 has another detail and does not count.
CSRF_REASONS = {
    "The Origin header is missing or not allowed.",
    "The CSRF token is missing or does not match.",
    "The CSRF token is not valid for this session.",
}


async def _lookup(h: bytes) -> SessionInfo | None:
    # Every role, so no role guard can answer 403 before the CSRF check runs.
    roles = tuple(role.value for role in Role)
    return SessionInfo("code-invention", "u-1", roles) if h == hash_session_id(SID) else None


def _app() -> FastAPI:
    settings = Settings(
        aiad_env="dev",
        session_secret=SECRET,
        entra_redirect_uri=f"{ORIGIN}/api/auth/callback",
    )
    return create_app(settings, session_lookup=_lookup)


def state_changing_routes(app: FastAPI) -> list[tuple[str, str]]:
    """List (method, path) from the live route table, hidden routes included; a Mount fails."""
    found: set[tuple[str, str]] = set()
    pending: list[BaseRoute] = list(app.routes)
    while pending:
        route = pending.pop()
        if isinstance(route, Mount):
            pytest.fail("a Mount exists; extend the CSRF route walker")
        for context in iter_route_contexts([route]):
            for method in context.methods or set():
                if method in UNSAFE_METHODS and context.path:
                    found.add((method, context.path))
    return sorted(found)


def test_req068_walker_fails_when_a_mount_exists() -> None:
    app = FastAPI()
    app.mount("/sub", FastAPI())
    with pytest.raises(pytest.fail.Exception, match="a Mount exists"):
        state_changing_routes(app)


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


def _attempts(good: str) -> dict[str, tuple[dict[str, str], dict[str, str]]]:
    session = {SESSION_COOKIE: SID}
    return {
        "no token": ({"Origin": ORIGIN}, session),
        "token in header only": ({"Origin": ORIGIN, CSRF_HEADER: good}, session),
        "token without origin": ({CSRF_HEADER: good}, {**session, CSRF_COOKIE: good}),
        "wrong origin with a valid token pair": (
            {"Origin": "https://evil.test", CSRF_HEADER: good},
            {**session, CSRF_COOKIE: good},
        ),
        "cookie only, no header": ({"Origin": ORIGIN}, {**session, CSRF_COOKIE: good}),
    }


def _cases() -> list[ParameterSet]:
    cases: list[ParameterSet] = []
    for key in state_changing_routes(_app()):
        if key in EXEMPT or not key[1].startswith("/api/"):
            continue
        marks = (
            [pytest.mark.xfail(strict=True, reason=f"known gap {KNOWN_GAPS[key]}")]
            if key in KNOWN_GAPS
            else []
        )
        cases.append(pytest.param(*key, marks=marks, id=f"{key[0]} {key[1]}"))
    return cases


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(("method", "path"), _cases())
async def test_req068_every_state_changing_route_returns_a_csrf_403(method: str, path: str) -> None:
    good = issue_token(SECRET, hash_session_id(SID))
    failures = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app()), base_url=ORIGIN) as c:
        for name, (headers, cookies) in _attempts(good).items():
            r = await c.request(method, _concrete(path), headers=headers, cookies=cookies, json={})
            detail = r.json().get("detail") if r.status_code == 403 else None
            if detail not in CSRF_REASONS:
                failures.append(f"{name}: {r.status_code} {detail}")
    assert failures == []
