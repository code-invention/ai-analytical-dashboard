"""OAuth start and callback for each provider, with PKCE (AIAD-492, REQ-097, REQ-099).

The token endpoints are fakes (httpx mock transport). Asana, Jira and HubSpot are not enabled in
the table, so a test replaces the entry. The test values are plainly fake.
"""

import dataclasses
import json
from collections.abc import Callable
from typing import Any, cast
from urllib.parse import parse_qs

import httpx
import pytest
import structlog
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from admin.test_credentials import KEY, A, B, _client, _stored
from admin.test_notion_oauth import (
    ACCESS,
    CLIENT_ID,
    CLIENT_PW,
    CODE,
    REFRESH,
    FakeNotion,
    web_session,
)
from admin.test_notion_oauth import _app as _notion_app
from aiad.admin.oauth import _challenge
from aiad.auth.session import SessionInfo
from aiad.config import Settings
from aiad.main import create_app
from aiad.sync import oauth_providers
from aiad.sync.credentials import parse_key, seal, unseal
from aiad.sync.oauth_tokens import OAuthClient

__all__ = ["web_session"]  # the fixture of the Notion tests, used by name

ASANA_REDIRECT = "https://dev.example.test/api/admin/connectors/asana/oauth/callback"
VERIFIER_SQL = "SELECT code_verifier FROM app.oauth_state"
ASANA_STORED = "SELECT kind, ciphertext FROM app.connector_credential WHERE source = 'asana'"
ASANA_FAILED = "/admin/data-sources?connect=asana&step=1&oauth=failed"


def _enable(monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    table = cast(dict[str, Any], oauth_providers.PROVIDERS)
    monkeypatch.setitem(table, source, dataclasses.replace(table[source], enabled=True))


def _settings(*sources: str, **extra: Any) -> Settings:
    values: dict[str, Any] = {
        "aiad_env": "dev",
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
        "credentials_encryption_key": SecretStr(KEY),
    }
    for source in sources:
        values[f"{source}_oauth_client_id"] = CLIENT_ID
        values[f"{source}_oauth_client_secret"] = SecretStr(CLIENT_PW)
        values[f"{source}_oauth_redirect_uri"] = ASANA_REDIRECT.replace("asana", source)
    return Settings(**{**values, **extra})


class FakeAsana:
    """A fake Asana token endpoint (form body); it records each request."""

    def __init__(self, answer: Callable[[dict[str, str]], httpx.Response] | None = None) -> None:
        self.bodies: list[dict[str, str]] = []
        self._answer = answer or self._ok

    @staticmethod
    def _ok(_: dict[str, str]) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "access_token": ACCESS,
                "refresh_token": REFRESH,
                "expires_in": 3600,
                "data": {"name": "Synthetic Person"},
            },
        )

    def client(self, settings: Settings) -> OAuthClient:
        def handler(request: httpx.Request) -> httpx.Response:
            body = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            self.bodies.append(body)
            return self._answer(body)

        return OAuthClient(settings, "asana", httpx.MockTransport(handler))


def _app(engine: AsyncEngine | None, settings: Settings, fake: FakeAsana | None = None) -> Any:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(A, "u-1", ("admin",))

    app = create_app(settings, engine=engine, session_lookup=lookup)
    if fake is not None:
        app.state.oauth_clients = {"asana": fake.client(settings)}
    return app


def _path(source: str, leaf: str) -> str:
    return f"/api/admin/connectors/{source}/oauth/{leaf}"


async def _start(app: Any, source: str = "asana") -> httpx.URL:
    async with _client(app) as client:
        response = await client.get(_path(source, "start"), follow_redirects=False)
    assert response.status_code == 302
    return httpx.URL(response.headers["location"])


async def _callback(app: Any, source: str = "asana", **params: str) -> httpx.Response:
    async with _client(app) as client:
        return await client.get(_path(source, "callback"), params=params, follow_redirects=False)


@pytest.mark.req("REQ-099")
def test_req099_the_s256_challenge_matches_the_rfc_7636_example() -> None:
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert _challenge(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


# --- 404 before any state is read or written (the engine here cannot connect at all) ---


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("leaf", ["start", "callback"])
@pytest.mark.parametrize(
    "source, enable, settings",
    [
        ("unknown", None, _settings("notion", "asana", "jira", "hubspot")),
        ("notion", None, _settings("notion", "asana", "jira", "hubspot")),  # not an API name
        ("jira", None, _settings("jira")),  # all three settings, provider not enabled
        ("asana", "asana", _settings()),  # enabled, no settings
        ("asana", "asana", _settings("asana", asana_oauth_redirect_uri="")),
        ("teamos", None, _settings()),
    ],
)
async def test_req097_a_source_that_is_not_available_is_a_404_before_any_state_access(
    monkeypatch: pytest.MonkeyPatch,
    leaf: str,
    source: str,
    enable: str | None,
    settings: Settings,
) -> None:
    if enable:
        _enable(monkeypatch, enable)
    # No server listens here: a read or a write of a state would fail with another status.
    engine = create_async_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    async with _client(_app(engine, settings)) as client:
        response = await client.get(_path(source, leaf), follow_redirects=False)
    await engine.dispose()
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.req("REQ-097")
async def test_req097_the_404_text_names_the_provider_with_its_label() -> None:
    engine = create_async_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    async with _client(_app(engine, _settings("hubspot"))) as client:  # settings, not enabled
        response = await client.get(_path("hubspot", "start"), follow_redirects=False)
    await engine.dispose()
    assert response.status_code == 404
    assert response.json()["detail"] == "HubSpot sign-in is not set up for this environment."


# --- start ---


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-099")
async def test_req099_start_redirects_with_scopes_and_a_pkce_challenge_and_seals_the_verifier(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    location = await _start(_app(app_engine, _settings("asana")))
    assert (location.host, location.path) == ("app.asana.com", "/-/oauth_authorize")
    params = location.params
    assert params["client_id"] == CLIENT_ID
    assert params["redirect_uri"] == ASANA_REDIRECT
    assert params["response_type"] == "code"
    assert params["scope"] == "workspaces:read projects:read tasks:read"
    assert params["code_challenge_method"] == "S256"
    assert params["state"]
    [(blob,)] = _stored(migrated_url, VERIFIER_SQL)
    sealed = unseal(parse_key(KEY), A, "oauth_state:asana", bytes(blob))
    assert _challenge(sealed["code_verifier"]) == params["code_challenge"]
    assert sealed["code_verifier"] not in str(location)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_start_without_pkce_has_no_challenge_and_no_verifier_column_value(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "jira")
    location = await _start(_app(app_engine, _settings("jira")), "jira")
    assert location.host == "auth.atlassian.com"
    assert location.params["audience"] == "api.atlassian.com"
    assert "code_challenge" not in location.params
    assert _stored(migrated_url, VERIFIER_SQL) == [(None,)]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_not_available_source_writes_and_deletes_no_state_row(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    app = _notion_app(app_engine, FakeNotion())
    async with _client(app) as client:
        started = await client.get(_path("teamos", "start"), follow_redirects=False)
    state = httpx.URL(started.headers["location"]).params["state"]
    bad = _app(app_engine, _settings("jira"))  # jira is in the table but not enabled
    for leaf in ("start", "callback"):
        async with _client(bad) as client:
            response = await client.get(_path("jira", leaf), params={"state": state})
        assert response.status_code == 404
    assert len(_stored(migrated_url, "SELECT 1 FROM app.oauth_state")) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_the_overview_shows_oauth_available_for_each_source(
    app_engine: AsyncEngine,
    migrated_url: str,
    clean_rows: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "jira")

    async def overview(settings: Settings) -> dict[str, bool]:
        async with _client(_app(app_engine, settings)) as client:
            listed = (await client.get("/api/admin/connectors")).json()
        return {c["source"]: c["oauthAvailable"] for c in listed}

    on = await overview(_settings("notion", "jira", "hubspot"))
    assert (on["teamos"], on["jira"], on["hubspot"], on["moco"]) == (True, True, False, False)
    off = await overview(_settings("notion", "hubspot"))  # jira has no settings
    assert (off["teamos"], off["jira"]) == (True, False)


# --- callback ---


@pytest.mark.integration
@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-070")
async def test_req099_the_callback_sends_the_verifier_of_its_own_start_and_saves_the_tokens(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    settings, fake = _settings("asana"), FakeAsana()
    app = _app(app_engine, settings, fake)
    params = (await _start(app)).params
    [(blob,)] = _stored(migrated_url, VERIFIER_SQL)
    verifier = unseal(parse_key(KEY), A, "oauth_state:asana", bytes(blob))["code_verifier"]
    with structlog.testing.capture_logs() as logs:
        response = await _callback(app, code=CODE, state=params["state"])
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=asana&step=2"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    [body] = fake.bodies
    assert body["code_verifier"] == verifier
    assert body["code"] == CODE
    everything = response.text + repr(response.headers) + repr(logs)
    for secret in (CODE, params["state"], verifier, ACCESS, REFRESH, CLIENT_PW):
        assert secret not in everything
    [(kind, stored)] = _stored(migrated_url, ASANA_STORED)
    assert kind == "oauth"
    assert unseal(parse_key(KEY), A, "asana", bytes(stored))["access_token"] == ACCESS
    audit = "SELECT input_summary FROM app.audit_event WHERE step_type = 'admin_change'"
    assert _stored(migrated_url, audit) == [("source=asana",)]
    assert verifier not in json.dumps(_stored(migrated_url, audit))
    assert _stored(migrated_url, "SELECT 1 FROM app.oauth_state") == []


@pytest.mark.integration
@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-068")
async def test_req099_a_state_row_without_a_verifier_saves_nothing_for_a_pkce_provider(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    fake = FakeAsana()
    app = _app(app_engine, _settings("asana"), fake)
    state = (await _start(app)).params["state"]
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app.oauth_state SET code_verifier = NULL"))
    engine.dispose()
    response = await _callback(app, code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == ASANA_FAILED
    assert fake.bodies == []
    assert _stored(migrated_url, ASANA_STORED) == []


@pytest.mark.integration
@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(
    ("tenant", "aad"),
    [(A, "oauth_state:notion"), (B, "oauth_state:asana")],  # another source, another tenant
)
async def test_req099_a_verifier_sealed_for_another_source_or_tenant_saves_nothing(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
    tenant: str,
    aad: str,
) -> None:
    _enable(monkeypatch, "asana")
    fake = FakeAsana()
    app = _app(app_engine, _settings("asana"), fake)
    state = (await _start(app)).params["state"]
    wrong = seal(parse_key(KEY), tenant, aad, {"code_verifier": "v" * 43})
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app.oauth_state SET code_verifier = :v"), {"v": wrong})
    engine.dispose()
    response = await _callback(app, code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == ASANA_FAILED
    assert fake.bodies == []
    assert _stored(migrated_url, ASANA_STORED) == []


@pytest.mark.integration
@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-068")
async def test_req099_a_used_state_of_a_pkce_provider_sends_no_second_token_request(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    fake = FakeAsana()
    app = _app(app_engine, _settings("asana"), fake)
    state = (await _start(app)).params["state"]
    first = await _callback(app, code=CODE, state=state)
    assert first.headers["location"] == "/admin/data-sources?connect=asana&step=2"
    [(_, stored)] = _stored(migrated_url, ASANA_STORED)
    again = await _callback(app, code=CODE, state=state)
    assert again.status_code == 303
    assert again.headers["location"] == ASANA_FAILED
    assert len(fake.bodies) == 1  # the verifier went with its state row: no second exchange
    assert [bytes(b) for _, b in _stored(migrated_url, ASANA_STORED)] == [bytes(stored)]


@pytest.mark.integration
@pytest.mark.req("REQ-068")
async def test_req068_a_state_of_one_source_at_the_callback_of_another_saves_nothing(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    fake = FakeAsana()
    settings = _settings("asana", "notion", notion_oauth_redirect_uri="https://dev.example.test/n")
    app = _app(app_engine, settings, fake)
    state = (await _start(app)).params["state"]  # a state of asana
    response = await _callback(app, "teamos", code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=1&oauth=failed"
    assert fake.bodies == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_access_denied_is_stopped_with_the_name_in_the_api_path(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    state = (await _start(app, "jira")).params["state"]
    response = await _callback(app, "jira", error="access_denied", state=state)
    assert response.headers["location"] == ("/admin/data-sources?connect=jira&step=1&oauth=stopped")
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
