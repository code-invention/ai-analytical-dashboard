"""Every state-changing route in the route table rejects a request without CSRF (REQ-068, REQ-050).

The test reads the routes from the app at run time, so a new route is covered with no change here.
"""

import httpx
import pytest
from _pytest.mark.structures import ParameterSet
from fastapi import APIRouter, FastAPI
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
ORIGIN_REASON = "The Origin header is missing or not allowed."
TOKEN_REASON = "The CSRF token is missing or does not match."  # noqa: S105
CSRF_REASONS = {ORIGIN_REASON, TOKEN_REASON, "The CSRF token is not valid for this session."}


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


def _children(route: BaseRoute) -> list[BaseRoute]:
    # An included router keeps its own table in `original_router`; a Router or Host has `routes`.
    router = getattr(route, "original_router", route)
    return list(getattr(router, "routes", []))


def _fail_on_mount(routes: list[BaseRoute]) -> None:
    for route in routes:
        if isinstance(route, Mount):
            pytest.fail("a Mount exists; extend the CSRF route walker")
        _fail_on_mount(_children(route))


def state_changing_routes(app: FastAPI) -> list[tuple[str, str]]:
    """List (method, path) from the live route table, hidden routes included; a Mount fails."""
    _fail_on_mount(list(app.routes))
    found: set[tuple[str, str]] = set()
    for context in iter_route_contexts(app.routes):
        for method in context.methods or set():
            if method in UNSAFE_METHODS and context.path:
                found.add((method, context.path))
    return sorted(found)


def test_req068_walker_fails_when_a_mount_exists() -> None:
    app = FastAPI()
    app.mount("/sub", FastAPI())
    with pytest.raises(pytest.fail.Exception, match="a Mount exists"):
        state_changing_routes(app)


def test_req068_walker_fails_when_a_mount_is_nested_in_a_router() -> None:
    router = APIRouter()
    router.mount("/sub", FastAPI())
    app = FastAPI()
    app.include_router(router, prefix="/api")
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


def _attempts(good: str) -> dict[str, tuple[dict[str, str], dict[str, str], str]]:
    """Each rejected attempt with the CSRF reason it must get."""
    session = {SESSION_COOKIE: SID}
    return {
        "no token": ({"Origin": ORIGIN}, session, TOKEN_REASON),
        "token in header only": ({"Origin": ORIGIN, CSRF_HEADER: good}, session, TOKEN_REASON),
        "token without origin": (
            {CSRF_HEADER: good},
            {**session, CSRF_COOKIE: good},
            ORIGIN_REASON,
        ),
        "wrong origin with a valid token pair": (
            {"Origin": "https://evil.test", CSRF_HEADER: good},
            {**session, CSRF_COOKIE: good},
            ORIGIN_REASON,
        ),
        "cookie only, no header": (
            {"Origin": ORIGIN},
            {**session, CSRF_COOKIE: good},
            TOKEN_REASON,
        ),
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
        for name, (headers, cookies, reason) in _attempts(good).items():
            r = await c.request(method, _concrete(path), headers=headers, cookies=cookies, json={})
            detail = r.json().get("detail") if r.status_code == 403 else None
            if detail != reason:
                failures.append(f"{name}: {r.status_code} {detail}, expected {reason}")
    assert failures == []


@pytest.mark.req("REQ-068")
async def test_req068_positive_control_a_valid_pair_and_origin_pass_the_csrf_check() -> None:
    # Without this, a drift in the allowed origin would reject every attempt above on the Origin
    # check, and the token checks would never run. Any status other than a CSRF 403 is fine.
    good = issue_token(SECRET, hash_session_id(SID))
    transport = httpx.ASGITransport(app=_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url=ORIGIN) as c:
        r = await c.post(
            "/api/widgets/validate",
            json={},
            headers={"Origin": ORIGIN, CSRF_HEADER: good},
            cookies={SESSION_COOKIE: SID, CSRF_COOKIE: good},
        )
    detail = r.json().get("detail") if r.status_code == 403 else None
    assert detail not in CSRF_REASONS, detail
