"""Auth routes: login, callback, logout and the CSRF token (REQ-050, REQ-068)."""

import asyncio
from typing import Annotated

import structlog
from fastapi import APIRouter, Cookie, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.auth.csrf import CSRF_COOKIE, issue_token
from aiad.auth.oidc import LoginError, OidcProvider
from aiad.auth.return_to import safe_return_to
from aiad.auth.session import (
    LOGIN_COOKIE,
    LOGIN_FLOW_SECONDS,
    NO_ACCESS_COOKIE,
    SESSION_COOKIE,
    create_login_session,
    delete_session,
    hash_session_id,
    new_session_id,
    problem,
    read_login_state,
    set_session_cookie,
    sign_login_state,
)
from aiad.config import Settings

_MAX_RETURN_TO = 1024  # the value is stored in a cookie
router = APIRouter(tags=["auth"])
log = structlog.get_logger()


def _configured(settings: Settings) -> bool:
    return all(
        (
            settings.entra_tenant_id,
            settings.entra_client_id,
            settings.entra_redirect_uri,
            settings.entra_client_secret.get_secret_value(),
            settings.session_secret.get_secret_value(),
        )
    )


def _clear_login_cookie(response: Response) -> Response:
    response.delete_cookie(LOGIN_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return response


def _checked_return_to(value: str | None) -> str:
    return safe_return_to(value) if value is None or len(value) <= _MAX_RETURN_TO else "/"


@router.get("/api/auth/login")
async def login(request: Request, returnTo: str | None = None) -> Response:  # noqa: N803
    settings: Settings = request.app.state.settings
    if not _configured(settings):
        return problem(503, "Login unavailable", "Login is not configured.", request.url.path)
    oidc: OidcProvider = request.app.state.oidc
    try:
        auth_uri, flow = await asyncio.to_thread(oidc.start)
    except LoginError:
        log.warning("login_start_failed")
        return problem(503, "Login unavailable", "Login cannot start.", request.url.path)
    response = RedirectResponse(auth_uri, status_code=302)
    secret = settings.session_secret.get_secret_value()
    state = {"flow": flow, "return_to": _checked_return_to(returnTo)}
    response.set_cookie(
        LOGIN_COOKIE,
        sign_login_state(secret, state),
        max_age=LOGIN_FLOW_SECONDS,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/api/auth/callback")
async def callback(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    path = request.url.path
    if not _configured(settings):
        return problem(503, "Login unavailable", "Login is not configured.", path)
    if "code" not in request.query_params or "state" not in request.query_params:
        incomplete = problem(400, "Login failed", "The sign-in response is incomplete.", path)
        return _clear_login_cookie(incomplete)
    saved = read_login_state(
        settings.session_secret.get_secret_value(), request.cookies.get(LOGIN_COOKIE)
    )
    if saved is None:
        failure = problem(400, "Login failed", "The login attempt is missing or expired.", path)
        return _clear_login_cookie(failure)
    oidc: OidcProvider = request.app.state.oidc
    try:
        identity = await oidc.complete(saved["flow"], dict(request.query_params))
    except LoginError as error:
        log.warning("login_rejected", reason=str(error))
        rejected = problem(400, "Login failed", "The sign-in response was rejected.", path)
        return _clear_login_cookie(rejected)
    session_id = new_session_id()
    engine: AsyncEngine = request.app.state.engine
    info = await create_login_session(
        engine, identity, hash_session_id(session_id), settings.session_absolute_hours
    )
    secret = settings.session_secret.get_secret_value()
    if info is None:
        # No session. A short-lived signed mark lets /api/me answer "none" (not 401, no login loop).
        denied = RedirectResponse(safe_return_to(saved.get("return_to")), status_code=302)
        denied.set_cookie(
            NO_ACCESS_COOKIE,
            sign_login_state(secret, {"access": "none"}),
            max_age=LOGIN_FLOW_SECONDS,
            path="/",
            secure=True,
            httponly=True,
            samesite="lax",
        )
        return _clear_login_cookie(denied)
    # Re-check on the way out: the cookie was signed by us, but the target is cheap to verify.
    response = RedirectResponse(safe_return_to(saved.get("return_to")), status_code=302)
    set_session_cookie(response, session_id, settings.session_absolute_hours * 3600)
    if NO_ACCESS_COOKIE in request.cookies:
        response.delete_cookie(
            NO_ACCESS_COOKIE, path="/", secure=True, httponly=True, samesite="lax"
        )
    return _clear_login_cookie(response)


@router.get("/api/auth/csrf")
async def csrf_token(
    request: Request,
    response: Response,
    session_id: Annotated[str, Cookie(alias=SESSION_COOKIE)],
) -> dict[str, str]:
    token = issue_token(request.app.state.session_secret, hash_session_id(session_id))
    response.set_cookie(CSRF_COOKIE, token, path="/", secure=True, httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return {"token": token}


@router.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    session_id: Annotated[str, Cookie(alias=SESSION_COOKIE)],
) -> Response:
    await delete_session(request.app.state.engine, hash_session_id(session_id))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")
    return response
