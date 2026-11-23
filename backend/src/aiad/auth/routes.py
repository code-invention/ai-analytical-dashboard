"""Logout and CSRF token routes (REQ-050, REQ-068). Login and callback are separate tasks."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from aiad.auth.csrf import CSRF_COOKIE, issue_token
from aiad.auth.session import SESSION_COOKIE, delete_session, hash_session_id

router = APIRouter(tags=["auth"])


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
