"""After a login no response body or Set-Cookie header holds a token (REQ-068, REQ-050).

The login runs through the real MSAL flow against the fake OIDC provider of `auth/test_login.py`.
The fake provider hands out an access token, a refresh token and an ID token; none may leak.
"""

import re

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER
from aiad.auth.session import LOGIN_COOKIE, SESSION_COOKIE
from auth.test_login import (
    StubHttp,
    _client,
    _nonce_sent_to_entra,
    _real_msal_oidc,
    _settings,
    _token,
    stack,  # noqa: F401  (fixture)
)
from db.conftest import migrated_url, owner_url  # noqa: F401  (database fixtures)

ORIGIN = _settings().entra_redirect_uri.removesuffix("/api/auth/callback")
# Three base64url parts joined by dots: the shape of every JWT.
JWT_SHAPE = re.compile(r"[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
# The cookies the app may set, with the attributes each must carry.
COOKIE_ATTRIBUTES = {
    SESSION_COOKIE: {"httponly", "secure", "samesite=lax", "path=/"},
    CSRF_COOKIE: {"httponly", "secure", "samesite=strict", "path=/"},
    LOGIN_COOKIE: {"httponly", "secure"},  # set on login start, cleared on the callback
}


def _leaks(responses: list[httpx.Response], secrets: set[str]) -> list[str]:
    found: list[str] = []
    for r in responses:
        # Header values are checked as well: Location, Set-Cookie and any custom header.
        text = r.text + " " + " ".join(v for _, v in r.headers.multi_items())
        found += [f"{r.request.url.path}: {s[:6]}..." for s in secrets if s in text]
        if JWT_SHAPE.search(text):
            found.append(f"{r.request.url.path}: JWT shape")
    return found


@pytest.mark.integration
@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-050")
async def test_req068_no_response_holds_a_token_and_only_known_cookies_are_set(
    stack: tuple[FastAPI, AsyncEngine],  # noqa: F811
) -> None:
    app, _ = stack
    http = StubHttp()
    app.state.oidc = _real_msal_oidc(http)
    responses: list[httpx.Response] = []
    async with app.router.lifespan_context(app), _client(app) as client:
        login = await client.get("/api/auth/login", params={"returnTo": "/"})
        responses.append(login)
        # The fake provider answers the code exchange with the three tokens.
        http.id_token = _token(nonce=_nonce_sent_to_entra(login.headers["location"]))
        state = next(
            v for k, v in httpx.URL(login.headers["location"]).params.multi_items() if k == "state"
        )
        responses.append(await client.get(f"/api/auth/callback?code=c&state={state}"))
        assert responses[-1].status_code == 302
        me = await client.get("/api/me")
        assert me.status_code == 200
        responses.append(me)
        csrf = await client.get("/api/auth/csrf")
        assert csrf.status_code == 200
        responses.append(csrf)
        pair = csrf.json()["token"]
        write = await client.post(
            "/api/widgets/validate",
            json={},
            headers={"Origin": ORIGIN, CSRF_HEADER: pair},
        )
        assert write.status_code == 422  # past the CSRF check; the empty spec fails validation
        responses.append(write)

    secrets = {"synthetic-access", "synthetic-refresh", http.id_token}
    # The CSRF token is not an auth token, so it may appear in the csrf response and the cookie.
    assert _leaks(responses, secrets) == []
    names: set[str] = set()
    for r in responses:
        for header in r.headers.get_list("set-cookie"):
            name = header.split("=", 1)[0]
            assert name in COOKIE_ATTRIBUTES, f"unexpected cookie {name}"
            attrs = {p.strip().lower() for p in header.split(";")[1:]}
            assert COOKIE_ATTRIBUTES[name] <= attrs, f"{name}: {attrs}"
            names.add(name)
    assert {SESSION_COOKIE, CSRF_COOKIE} <= names
