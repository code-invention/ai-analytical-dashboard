"""Server session: opaque cookie ID, SHA-256 stored, lookup before a tenant is set (ADR-004).

Both database calls go through SECURITY DEFINER functions (migration 0005). The API role has
no pre-login RLS policy; the functions return only the columns named here.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from aiad.auth.csrf import csrf_violation
from aiad.tenancy.context import TenantContext

log = structlog.get_logger()

SESSION_COOKIE = "__Host-aiad_session"
LOGIN_COOKIE = "__Host-aiad_login"
NO_ACCESS_COOKIE = "__Host-aiad_noaccess"
LOGIN_FLOW_SECONDS = 600
PUBLIC_PATHS = frozenset({"/api/auth/login", "/api/auth/callback"})
# The webhook route has no session: it verifies a signature instead (AIAD-200, REQ-014).
PUBLIC_PREFIXES = ("/api/webhooks/",)


@dataclass(frozen=True)
class Identity:
    """The ID-token claims AIAD keeps; every Entra token is dropped before this exists."""

    object_id: str
    display_name: str
    email: str
    groups: tuple[str, ...]


@dataclass(frozen=True)
class SessionInfo:
    tenant_id: str
    user_id: str
    roles: tuple[str, ...]


Lookup = Callable[[bytes], Awaitable[SessionInfo | None]]


def new_session_id() -> str:
    return secrets.token_urlsafe(32)


def hash_session_id(session_id: str) -> bytes:
    return hashlib.sha256(session_id.encode()).digest()


def set_session_cookie(response: Response, session_id: str, max_age: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=max_age,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )


def _mac(secret: str, body: bytes) -> bytes:
    return hmac.new(secret.encode(), body, hashlib.sha256).digest()


def sign_login_state(secret: str, state: dict[str, Any]) -> str:
    """Pack the login flow into a signed value for the short-lived login cookie."""
    body = json.dumps({**state, "exp": int(time.time()) + LOGIN_FLOW_SECONDS}).encode()
    return f"{_b64(body)}.{_b64(_mac(secret, body))}"


def read_login_state(secret: str, value: str | None) -> dict[str, Any] | None:
    if not value or "." not in value:
        return None
    body_part, _, mac_part = value.partition(".")
    try:
        body, mac = (
            base64.urlsafe_b64decode(body_part + "=="),
            base64.urlsafe_b64decode(mac_part + "=="),
        )
        if not hmac.compare_digest(_mac(secret, body), mac):
            return None
        state: dict[str, Any] = json.loads(body)
    except ValueError:
        return None
    return state if state.get("exp", 0) > time.time() else None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _info(row: Any) -> SessionInfo:
    return SessionInfo(str(row.out_tenant_id), str(row.out_user_id), tuple(row.out_roles))


async def lookup_session(
    engine: AsyncEngine,
    session_hash: bytes,
    now: datetime | None = None,
    idle_minutes: int = 60,
) -> SessionInfo | None:
    """Find a live session and mark it seen; idle or past-absolute sessions return None."""
    async with engine.begin() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT out_tenant_id, out_user_id, out_roles"
                    " FROM app.session_lookup(:h, :now, :idle)"
                ),
                {"h": session_hash, "now": now or datetime.now(UTC), "idle": idle_minutes},
            )
        ).first()
    return _info(row) if row else None


async def delete_session(engine: AsyncEngine, session_hash: bytes) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT app.session_delete(:h)"), {"h": session_hash})


async def share_prebuilt(
    conn: AsyncConnection, tenant_id: object, user_id: object, roles: Sequence[str]
) -> None:
    """Share the standard dashboards with the user; it never fails the caller's transaction."""
    # The savepoint keeps the session row when the share errors.
    try:
        async with conn.begin_nested():
            await conn.execute(
                text(
                    "SELECT set_config('app.tenant_id', :t, true),"
                    " set_config('app.user_id', :u, true), set_config('app.roles', :r, true)"
                ),
                {"t": str(tenant_id), "u": str(user_id), "r": ",".join(roles)},
            )
            await conn.execute(text("SELECT app.share_prebuilt_dashboards()"))
    except Exception as error:
        log.warning("prebuilt_share_failed", error_class=type(error).__name__)


async def create_login_session(
    engine: AsyncEngine, identity: Identity, session_hash: bytes, absolute_hours: int
) -> SessionInfo | None:
    """Map groups to a tenant, upsert the user and store the session; None means no access."""
    async with engine.begin() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT out_tenant_id, out_user_id, out_roles FROM app.login_create_session("
                    ":oid, :name, :email, CAST(:groups AS text[]), :h, :exp)"
                ),
                {
                    "oid": identity.object_id,
                    "name": identity.display_name,
                    "email": identity.email,
                    "groups": list(identity.groups),
                    "h": session_hash,
                    "exp": datetime.now(UTC) + timedelta(hours=absolute_hours),
                },
            )
        ).first()
        if row is None:
            return None
        await share_prebuilt(conn, row.out_tenant_id, row.out_user_id, row.out_roles)
    return _info(row)


def problem(status: int, title: str, detail: str, instance: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": title,
            "status": status,
            "detail": detail,
            "instance": instance,
        },
    )


class SessionGuardMiddleware(BaseHTTPMiddleware):
    """401 without a valid session, 403 on a failed CSRF or Origin check (REQ-050, REQ-068).

    The login routes are public. The session check runs first so an expired cookie gets 401.
    """

    def __init__(self, app: Any, lookup: Lookup, csrf_secret: str, allowed_origin: str) -> None:
        super().__init__(app)
        self._lookup = lookup
        self._csrf_secret = csrf_secret
        self._allowed_origin = allowed_origin

    def _has_no_access_mark(self, request: Request) -> bool:
        state = read_login_state(self._csrf_secret, request.cookies.get(NO_ACCESS_COOKIE))
        return state is not None and state.get("access") == "none"

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if not path.startswith("/api/") or path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES):
            return await call_next(request)
        cookie = request.cookies.get(SESSION_COOKIE)
        info = await self._lookup(hash_session_id(cookie)) if cookie else None
        if info is None and self._has_no_access_mark(request):
            # Signed in at Entra, but in no AIAD group: no session exists, and no data is served.
            if path == "/api/me" and request.method == "GET":
                return JSONResponse({"access": "none"}, headers={"Cache-Control": "no-store"})
            return problem(403, "No access", "Your account has no AIAD group.", path)
        if info is None:
            return problem(401, "Unauthorized", "A valid session is required.", path)
        reason = csrf_violation(
            request, self._csrf_secret, hash_session_id(cookie or ""), self._allowed_origin
        )
        if reason:
            return problem(403, "Forbidden", reason, path)
        request.state.tenant_context = TenantContext(info.tenant_id, info.user_id, info.roles)
        return await call_next(request)
