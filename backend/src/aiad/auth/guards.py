"""Route role guards (AIAD-125, REQ-053, ADR-004).

The session middleware proves the session and sets request.state.tenant_context. These
dependencies check the role on top. Management routes reject an Admin without Management.
"""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, RouteContext, iter_route_contexts

from aiad.tenancy.context import TenantContext

MANAGEMENT = "management"
ADMIN = "admin"
# Only these routes may rely on a session alone; every other route needs a role guard.
SESSION_ONLY_PATHS = frozenset({"/api/me", "/api/me/active-tenant"})


def is_exempt(path: str) -> bool:
    return path == "/health" or path.startswith("/api/auth/")


class AccessDeniedError(Exception):
    """The session is valid but its roles do not allow the route; mapped to HTTP 403."""


def _context(request: Request) -> TenantContext:
    context: TenantContext | None = getattr(request.state, "tenant_context", None)
    if context is None:
        raise AccessDeniedError("A valid session is required.")
    return context


def require_session(request: Request) -> TenantContext:
    """Any signed-in role (for example /api/me)."""
    return _context(request)


def require_management(request: Request) -> TenantContext:
    context = _context(request)
    if MANAGEMENT not in context.roles:
        raise AccessDeniedError("The Management role is required.")
    return context


def require_admin(request: Request) -> TenantContext:
    context = _context(request)
    if ADMIN not in context.roles:
        raise AccessDeniedError("The Admin role is required.")
    return context


def require_admin_or_management(request: Request) -> TenantContext:
    context = _context(request)
    if ADMIN not in context.roles and MANAGEMENT not in context.roles:
        raise AccessDeniedError("The Admin or Management role is required.")
    return context


ManagementContext = Annotated[TenantContext, Depends(require_management)]
AdminContext = Annotated[TenantContext, Depends(require_admin)]

GUARDS = frozenset(
    {require_session, require_management, require_admin, require_admin_or_management}
)


def api_routes(app: FastAPI) -> list[RouteContext]:
    """Every API route with its included-router dependencies (FastAPI wraps included routers)."""
    return [c for c in iter_route_contexts(app.routes) if isinstance(c.original_route, APIRoute)]


def guards_of(route: RouteContext) -> set[object]:
    """The role guards in the route's dependency tree, including router-level ones."""

    def calls(dependant: Dependant) -> set[object]:
        found: set[object] = {dependant.call} if dependant.call else set()
        for sub in dependant.dependencies:
            found |= calls(sub)
        return found

    return calls(route.dependant) & GUARDS


def route_label(route: RouteContext) -> str:
    return f"{sorted(route.methods or [])} {route.path}"


def unguarded_routes(app: FastAPI) -> list[str]:
    """Non-exempt routes with no role guard, or a session guard off the allow-list."""
    return [
        route_label(route)
        for route in api_routes(app)
        if not is_exempt(route.path or "")
        and not (
            guards_of(route) - {require_session}
            or (require_session in guards_of(route) and route.path in SESSION_ONLY_PATHS)
        )
    ]
