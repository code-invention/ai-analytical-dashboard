from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import httpx
import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import RouteContext
from pydantic import SecretStr

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.guards import (
    api_routes,
    guards_of,
    is_exempt,
    require_admin,
    require_admin_or_management,
    require_management,
    require_session,
    unguarded_routes,
)
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.tenancy.deps import get_tenant_session

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}


async def _no_rows_session() -> AsyncIterator[Any]:
    """A stub session that finds no rows, so routes past the guard need no database."""
    session = MagicMock()
    created = SimpleNamespace(id=UUID(int=0), title="", created_at=datetime(2026, 1, 1, tzinfo=UTC))
    result = MagicMock(all=lambda: [], first=lambda: None, one=lambda: created)
    result.__iter__.return_value = iter([])
    session.execute = AsyncMock(return_value=result)
    yield session


def _app(roles: tuple[str, ...]) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo("code-invention", "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, session_lookup=lookup)
    app.dependency_overrides[get_tenant_session] = _no_rows_session
    probes = APIRouter()

    @probes.get("/api/admin/probe", dependencies=[Depends(require_admin)])
    async def admin_probe() -> dict[str, str]:
        return {}

    app.include_router(probes)
    return app


def _routes(app: FastAPI, guard: object) -> list[RouteContext]:
    return [r for r in api_routes(app) if not is_exempt(r.path or "") and guard in guards_of(r)]


async def _call(app: FastAPI, route: RouteContext) -> httpx.Response:
    path = (route.path or "").replace("{", "").replace("}", "")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    ) as client:
        return await client.request(sorted(route.methods or [])[0], path, json={})


def _management_route_paths() -> list[str]:
    return [r.path or "" for r in _routes(_app(("management",)), require_management)]


@pytest.mark.req("REQ-053")
def test_every_route_except_health_and_auth_has_a_guard() -> None:
    assert api_routes(_app(("management",)))
    assert unguarded_routes(_app(("management",))) == []


@pytest.mark.req("REQ-053")
def test_registry_check_reports_a_route_without_a_guard() -> None:
    app = _app(("management",))

    @app.get("/api/forgotten")
    async def forgotten() -> dict[str, str]:
        return {}

    assert unguarded_routes(app) == ["['GET'] /api/forgotten"]


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("path", _management_route_paths())
@pytest.mark.parametrize("roles", [("admin",), ("guest",), ()])
async def test_management_route_returns_403_without_management(
    path: str, roles: tuple[str, ...]
) -> None:
    app = _app(roles)
    route = next(r for r in _routes(app, require_management) if r.path == path)
    response = await _call(app, route)
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("roles", [("management",), ("admin", "management")])
async def test_management_routes_admit_management_users(roles: tuple[str, ...]) -> None:
    app = _app(roles)
    routes = _routes(app, require_management)
    assert routes
    for route in routes:
        assert (await _call(app, route)).status_code != 403, route.path


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize(("roles", "expected"), [(("management",), 403), (("admin",), 200)])
async def test_admin_guard_admits_only_admin(roles: tuple[str, ...], expected: int) -> None:
    app = _app(roles)
    route = next(r for r in _routes(app, require_admin) if r.path == "/api/admin/probe")
    assert (await _call(app, route)).status_code == expected


@pytest.mark.req("REQ-053")
async def test_me_route_stays_open_to_an_admin_without_management() -> None:
    app = _app(("admin",))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test", cookies=_COOKIES
    ) as c:
        response = await c.put("/api/me/active-tenant", json={}, headers=_HEADERS)
    assert response.status_code != 403


@pytest.mark.req("REQ-053")
async def test_guard_denies_when_no_tenant_context_is_set() -> None:
    from starlette.requests import Request

    from aiad.auth.guards import AccessDeniedError, require_session

    with pytest.raises(AccessDeniedError):
        require_session(Request({"type": "http", "state": {}}))


@pytest.mark.req("REQ-053")
def test_registry_reports_a_session_only_route_outside_the_allow_list() -> None:
    app = _app(("management",))

    @app.get("/api/secret-data", dependencies=[Depends(require_session)])
    async def secret() -> dict[str, str]:
        return {}

    assert unguarded_routes(app) == ["['GET'] /api/secret-data"]


@pytest.mark.req("REQ-053")
def test_health_exemption_matches_exactly() -> None:
    assert is_exempt("/health")
    assert not is_exempt("/healthz")
    assert not is_exempt("/health/data")
    assert is_exempt("/api/auth/login")
    assert not is_exempt("/api/authx")


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize(
    ("roles", "expected"),
    [(("admin",), 200), (("management",), 200), (("guest",), 403), ((), 403)],
)
async def test_admin_or_management_guard_admits_either_role(
    roles: tuple[str, ...], expected: int
) -> None:
    app = _app(roles)
    route = next(r for r in _routes(app, require_admin_or_management) if r.path == "/api/metrics")
    assert (await _call(app, route)).status_code == expected
