"""Notion OAuth start and callback, token storage and refresh (AIAD-384, REQ-096).

The Notion token endpoint is a fake (httpx mock transport). The test values are plainly fake.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx
import structlog
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from admin.test_credentials import KEY, A, _client, _stored
from aiad.admin import oauth as notion_oauth
from aiad.admin.access_messages import run_failure
from aiad.auth.session import SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.sync import oauth_tokens
from aiad.sync.budget import RequestBudget
from aiad.sync.credentials import parse_key, seal, unseal
from aiad.sync.factories import make_open_connector
from aiad.sync.http import SourceClient
from aiad.sync.oauth_tokens import (
    OAuthClient,
    OAuthClientRejected,
    SourceAccessEnded,
    TokenSet,
    refresh_stored_token,
    token_values,
)
from aiad.sync.runs import error_class
from aiad.tenancy.worker import run_job
from isolation.support import role_url
from sync.bearer import FakeBearer

START = "/api/admin/connectors/teamos/oauth/start"
CALLBACK = "/api/admin/connectors/teamos/oauth/callback"
REDIRECT = "https://dev.example.test/api/admin/connectors/teamos/oauth/callback"
# Fake values, built from parts so that no scanner reads them as a real credential.
CODE = "-".join(("test", "code", "1"))
ACCESS = "-".join(("test", "access", "1"))
REFRESH = "-".join(("test", "refresh", "1"))
ACCESS_2 = "-".join(("test", "access", "2"))
REFRESH_2 = "-".join(("test", "refresh", "2"))
CLIENT_ID = "test-client-id"
CLIENT_PW = "-".join(("test", "client", "pw"))
SESSION = "synthetic"
STORED = "SELECT kind, ciphertext FROM app.connector_credential WHERE source = 'notion'"
AUDIT = "SELECT tool_name, input_summary FROM app.audit_event WHERE step_type = 'admin_change'"
SEED_USER = (
    "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email, roles)"
    " VALUES ('code-invention', 'oauth-test', 'Test User', 'test@example.test',"
    " ARRAY['admin']) RETURNING user_id"
)


def _settings(**extra: Any) -> Settings:
    values: dict[str, Any] = {
        "aiad_env": "dev",
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
        "credentials_encryption_key": SecretStr(KEY),
        "notion_oauth_client_id": CLIENT_ID,
        "notion_oauth_client_secret": SecretStr(CLIENT_PW),
        "notion_oauth_redirect_uri": REDIRECT,
    }
    return Settings(**{**values, **extra})


class FakeNotion:
    """A fake Notion token endpoint; it records each request."""

    def __init__(self, answer: Callable[[dict[str, Any]], httpx.Response] | None = None) -> None:
        self.requests: list[httpx.Request] = []
        self._answer = answer or self._ok

    @staticmethod
    def _ok(body: dict[str, Any]) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "access_token": ACCESS if body["grant_type"] == "authorization_code" else ACCESS_2,
                "refresh_token": REFRESH
                if body["grant_type"] == "authorization_code"
                else REFRESH_2,
                "bot_id": "bot-1",
                "workspace_name": "Synthetic Workspace",
                "owner": {"type": "user", "user": {"name": "Synthetic Person"}},
            },
        )

    def client(self, settings: Settings) -> OAuthClient:
        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return self._answer(json.loads(request.content))

        return OAuthClient(settings, "notion", httpx.MockTransport(handler))


def _app(
    engine: AsyncEngine, notion: FakeNotion | None = None, tenant: str = A, **extra: Any
) -> Any:
    settings = _settings(**extra)

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", ("admin",))

    app = create_app(settings, engine=engine, session_lookup=lookup)
    if notion is not None:
        app.state.oauth_clients = {"notion": notion.client(settings)}
    return app


@pytest.fixture
def web_session(migrated_url: str) -> Iterator[None]:
    """A real session row, because app.oauth_state references app.web_session."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        user = conn.execute(text(SEED_USER)).scalar_one()
        conn.execute(
            text(
                "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
                " VALUES (:h, 'code-invention', :u, now() + interval '1 hour')"
            ),
            {"h": hash_session_id(SESSION), "u": user},
        )
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.user_account WHERE entra_object_id = 'oauth-test'"))
    engine.dispose()


@pytest.fixture
async def worker_engine(migrated_url: str, clean_rows: None) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


async def _start(app: Any) -> str:
    async with _client(app) as client:
        response = await client.get(START, follow_redirects=False)
    assert response.status_code == 302
    return httpx.URL(response.headers["location"]).params["state"]


async def _callback(app: Any, **params: str) -> httpx.Response:
    async with _client(app) as client:
        return await client.get(CALLBACK, params=params, follow_redirects=False)


def _assert_failed(response: httpx.Response) -> None:
    """ADR-009 item 6: an unknown state redirects to step 1 with the fixed failure (no problem)."""
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=1&oauth=failed"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert "content-type" not in response.headers  # no problem body


def _nothing_saved(url: str) -> bool:
    return _stored(url, STORED) == [] and _stored(url, AUDIT) == []


# --- start ---


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.parametrize(
    "setting",
    [
        {"notion_oauth_client_id": ""},
        {"notion_oauth_client_secret": SecretStr("")},
        {"notion_oauth_redirect_uri": ""},
    ],
)
async def test_req096_start_is_a_fixed_404_problem_when_a_setting_is_empty(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, setting: dict[str, Any]
) -> None:
    app = _app(app_engine, **setting)
    async with _client(app) as client:
        response = await client.get(START, follow_redirects=False)
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["detail"] == "Notion sign-in is not set up for this environment."
    assert _stored(migrated_url, "SELECT 1 FROM app.oauth_state") == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-002")
async def test_req096_start_redirects_with_the_fixed_redirect_uri_and_stores_the_hash_only(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    app = _app(app_engine)
    async with _client(app) as client:
        response = await client.get(
            START, headers={"Host": "attacker.example.test"}, follow_redirects=False
        )
    assert response.status_code == 302
    location = httpx.URL(response.headers["location"])
    assert location.host == "api.notion.com"
    assert location.path == "/v1/oauth/authorize"
    params = location.params
    assert params["redirect_uri"] == REDIRECT
    assert params["client_id"] == CLIENT_ID
    assert params["response_type"] == "code"
    assert params["owner"] == "user"
    assert CLIENT_PW not in response.headers["location"]
    [(stored,)] = _stored(migrated_url, "SELECT state_hash FROM app.oauth_state")
    assert bytes(stored) != params["state"].encode()
    assert len(bytes(stored)) == 32


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_second_start_replaces_the_older_state_of_the_session(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    app = _app(app_engine)
    first = await _start(app)
    await _start(app)
    assert len(_stored(migrated_url, "SELECT 1 FROM app.oauth_state")) == 1
    _assert_failed(await _callback(app, code=CODE, state=first))


# --- callback ---


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-070")
async def test_req096_a_database_failure_at_the_save_redirects_to_step_1_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken_save(session: Any, *args: Any, **kwargs: Any) -> None:
        await session.execute(text("SELECT 1 / 0"))  # a real database error inside the save

    monkeypatch.setattr(notion_oauth, "save_credentials", broken_save)
    app = _app(app_engine, FakeNotion())
    state = await _start(app)
    with structlog.testing.capture_logs() as logs:
        response = await _callback(app, code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=1&oauth=failed"
    assert _nothing_saved(migrated_url)
    everything = response.text + repr(response.headers) + repr(logs)
    for secret in (CODE, state, ACCESS, REFRESH, CLIENT_PW):
        assert secret not in everything
    assert [e["result"] for e in logs if e.get("event") == "oauth_callback"] == ["not_saved"]


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-068")
async def test_req096_a_valid_callback_stores_the_tokens_encrypted_and_redirects_to_step_2(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    state = await _start(app)
    with structlog.testing.capture_logs() as logs:
        response = await _callback(app, code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=2"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    everything = response.text + repr(response.headers) + repr(logs)
    for secret in (CODE, state, ACCESS, REFRESH, CLIENT_PW):
        assert secret not in everything
    [request] = notion.requests
    assert request.headers["authorization"].startswith("Basic ")
    assert json.loads(request.content) == {
        "grant_type": "authorization_code",
        "code": CODE,
        "redirect_uri": REDIRECT,
    }
    [(kind, blob)] = _stored(migrated_url, STORED)
    assert kind == "oauth"
    values = unseal(parse_key(KEY), A, "notion", bytes(blob))
    assert values["access_token"] == ACCESS
    assert values["refresh_token"] == REFRESH
    assert values["bot_id"] == "bot-1"
    assert "Synthetic" not in json.dumps(values)  # owner and workspace name are dropped
    assert _stored(migrated_url, AUDIT) == [("connector.access_saved", "source=teamos")]
    assert _stored(migrated_url, "SELECT 1 FROM app.oauth_state") == []


def _set_status(url: str, status: str) -> None:
    owner = create_engine(url)
    with owner.begin() as conn:
        conn.execute(
            text("UPDATE app.tenant SET status = :s WHERE tenant_id = :t"), {"s": status, "t": A}
        )
    owner.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-096")
async def test_req085_the_oauth_flow_needs_no_setup_checklist(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    """The status column still says `onboarding`: no route reads it (REQ-085, 2026-12-16)."""
    notion = FakeNotion()
    app = _app(app_engine, notion)
    _set_status(migrated_url, "onboarding")
    try:
        state = await _start(app)
        response = await _callback(app, code=CODE, state=state)
    finally:
        _set_status(migrated_url, "live")
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=2"
    [(kind, _blob)] = _stored(migrated_url, STORED)
    assert kind == "oauth"


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_used_state_is_refused_and_saves_nothing_more(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    state = await _start(app)
    assert (await _callback(app, code=CODE, state=state)).status_code == 303
    _assert_failed(await _callback(app, code=CODE, state=state))
    assert len(notion.requests) == 1
    assert _stored(migrated_url, AUDIT) == [("connector.access_saved", "source=teamos")]


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.parametrize("state", ["", "wrong-state"])
async def test_req096_a_missing_or_wrong_state_redirects_to_step_1_and_saves_nothing(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, state: str
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    await _start(app)
    _assert_failed(await _callback(app, code=CODE, state=state))
    assert notion.requests == []
    assert _nothing_saved(migrated_url)


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_an_expired_state_redirects_to_step_1_and_saves_nothing(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    state = await _start(app)
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app.oauth_state SET created_at = now() - interval '11 minutes'"))
    engine.dispose()
    _assert_failed(await _callback(app, code=CODE, state=state))
    assert notion.requests == []
    assert _nothing_saved(migrated_url)


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_state_of_another_session_or_tenant_redirects_to_step_1(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    state = await _start(app)
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        # Same state, another tenant: the tenant of the callback does not match.
        conn.execute(text("UPDATE app.oauth_state SET tenant_id = 'ew-tec'"))
    engine.dispose()
    _assert_failed(await _callback(app, code=CODE, state=state))
    assert notion.requests == []
    assert _nothing_saved(migrated_url)
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app.oauth_state SET tenant_id = 'code-invention'"))
        conn.execute(
            text(
                "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
                " SELECT :h, tenant_id, user_id, expires_at FROM app.web_session LIMIT 1"
            ),
            {"h": hash_session_id("other-session")},
        )
        conn.execute(
            text("UPDATE app.oauth_state SET session_hash = :h"),
            {"h": hash_session_id("other-session")},
        )
    engine.dispose()
    _assert_failed(await _callback(app, code=CODE, state=state))
    assert _nothing_saved(migrated_url)


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_access_denied_redirects_to_step_1_as_stopped_and_saves_nothing(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion()
    app = _app(app_engine, notion)
    state = await _start(app)
    response = await _callback(app, error="access_denied", state=state)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=1&oauth=stopped"
    assert notion.requests == []
    assert _nothing_saved(migrated_url)
    assert _stored(migrated_url, "SELECT 1 FROM app.oauth_state") == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_refused_code_redirects_to_step_1_as_failed_and_saves_nothing(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    notion = FakeNotion(lambda _: httpx.Response(400, json={"error": "invalid_grant"}))
    app = _app(app_engine, notion)
    state = await _start(app)
    response = await _callback(app, code=CODE, state=state)
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=1&oauth=failed"
    assert _nothing_saved(migrated_url)


# --- refresh ---


async def _seed_oauth(engine: AsyncEngine, migrated_url: str) -> bytes:
    """Store the OAuth tokens of tenant A the way the callback does."""
    values = {"access_token": ACCESS, "refresh_token": REFRESH, "bot_id": "bot-1"}
    blob = seal(parse_key(KEY), A, "notion", values)
    admin = create_engine(migrated_url)
    with admin.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'notion', :b, 'oauth')"
            ),
            {"t": A, "b": blob},
        )
    admin.dispose()
    return blob


def _current(migrated_url: str) -> dict[str, str]:
    [(_, blob)] = _stored(migrated_url, STORED)
    return unseal(parse_key(KEY), A, "notion", bytes(blob))


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_refresh_stores_the_new_pair_and_a_second_caller_reuses_it(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    notion = FakeNotion()
    client = notion.client(_settings())
    key = parse_key(KEY)
    assert await refresh_stored_token(worker_engine, key, client, A, ACCESS) == ACCESS_2
    assert _current(migrated_url)["refresh_token"] == REFRESH_2
    # A second caller still holds the old token: it gets the stored one, with no Notion call.
    assert await refresh_stored_token(worker_engine, key, client, A, ACCESS) == ACCESS_2
    assert len(notion.requests) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_failed_refresh_ends_the_access_and_the_overview_says_so(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    notion = FakeNotion(lambda _: httpx.Response(400, json={"error": "invalid_grant"}))
    with pytest.raises(SourceAccessEnded) as raised:
        await refresh_stored_token(
            worker_engine, parse_key(KEY), notion.client(_settings()), A, ACCESS
        )
    stored = error_class(raised.value)
    assert stored == "SourceAccessEnded"
    failure_class, message = run_failure("teamos", stored)
    assert failure_class == "access_ended"
    assert message == "The Notion access ended. Connect Notion again."
    assert _current(migrated_url)["refresh_token"] == REFRESH  # the stored tokens stay


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_refused_client_is_access_rejected_and_keeps_the_tokens(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    notion = FakeNotion(lambda _: httpx.Response(401, json={"error": "invalid_client"}))
    with pytest.raises(OAuthClientRejected) as raised:
        await refresh_stored_token(
            worker_engine, parse_key(KEY), notion.client(_settings()), A, ACCESS
        )
    assert error_class(raised.value) == "SourceAccessRejected"
    assert _current(migrated_url)["access_token"] == ACCESS


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_the_store_function_writes_only_when_the_old_value_matches(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    blob = await _seed_oauth(worker_engine, migrated_url)
    new = seal(parse_key(KEY), A, "notion", {"access_token": "x", "refresh_token": "y"})
    sql = text("SELECT app.store_refreshed_token('notion', :old, :new)")

    async def call(old: bytes) -> bool:
        async def job(session: Any) -> bool:
            return bool((await session.execute(sql, {"old": old, "new": new})).scalar_one())

        return await run_job(worker_engine, A, job)

    assert await call(b"x" * 40) is False
    assert await call(blob) is True
    assert _current(migrated_url)["access_token"] == "x"  # noqa: S105


@pytest.mark.req("REQ-096")
async def test_req096_a_401_refreshes_once_and_a_second_401_ends_the_access() -> None:
    bearer = FakeBearer(ACCESS, [ACCESS_2])
    calls = bearer.refused

    base = "https://api.notion.com"
    budget = RequestBudget(limit=100, window_seconds=60)
    with respx.mock(base_url=base) as router:
        route = router.get("/v1/users/me")
        route.side_effect = [httpx.Response(401), httpx.Response(200, json={})]
        async with SourceClient("notion", base, budget, refresh_bearer=bearer) as client:
            assert (await client.get("/v1/users/me")).status_code == 200
        assert calls == [ACCESS]
        assert route.calls.last.request.headers["authorization"] == f"Bearer {ACCESS_2}"
        route.side_effect = [httpx.Response(401), httpx.Response(401)]
        again = FakeBearer(ACCESS, [ACCESS_2])
        async with SourceClient("notion", base, budget, refresh_bearer=again) as client:
            with pytest.raises(SourceAccessEnded):
                await client.get("/v1/users/me")


@pytest.mark.req("REQ-096")
def test_req096_the_token_values_hold_no_owner_or_workspace_data() -> None:
    values = token_values(TokenSet(ACCESS, REFRESH, "bot-1", expires_in=3600))
    assert set(values) == {"access_token", "refresh_token", "bot_id", "obtained_at", "expires_at"}
    assert "expires_at" not in token_values(TokenSet(ACCESS, REFRESH, "bot-1"))


# --- review fixes (PR 387) ---


async def _seed_row(migrated_url: str, tenant: str, kind: str, values: dict[str, str]) -> None:
    blob = seal(parse_key(KEY), tenant, "notion", values)
    admin = create_engine(migrated_url)
    with admin.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'notion', :b, :k)"
            ),
            {"t": tenant, "b": blob, "k": kind},
        )
    admin.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-002")
async def test_req096_the_overview_shows_the_access_kind_of_the_own_tenant_only(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    await _seed_row(
        migrated_url, A, "oauth", {"access_token": ACCESS, "refresh_token": REFRESH, "bot_id": "b"}
    )
    await _seed_row(migrated_url, "ew-tec", "api_key", {"secret": "synthetic-key-1"})
    async with _client(_app(app_engine)) as client:
        response = await client.get("/api/admin/connectors")
    listed = {c["source"]: c for c in response.json()}
    assert (listed["teamos"]["accessKind"], listed["teamos"]["oauthAvailable"]) == ("oauth", True)
    assert (listed["moco"]["accessKind"], listed["moco"]["oauthAvailable"]) == (None, False)
    assert all(c["oauthAvailable"] is False for s, c in listed.items() if s != "teamos")
    for value in (ACCESS, REFRESH, "synthetic-key-1"):
        assert value not in response.text
    async with _client(_app(app_engine, tenant="ew-tec")) as client:
        other = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert other["teamos"]["accessKind"] == "api_key"  # the value of tenant B, not of A


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.parametrize(
    "setting",
    [
        {"notion_oauth_client_id": ""},
        {"notion_oauth_client_secret": SecretStr("")},
        {"notion_oauth_redirect_uri": ""},
    ],
)
async def test_req096_oauth_is_not_available_when_a_setting_is_empty(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None, setting: dict[str, Any]
) -> None:
    async with _client(_app(app_engine, **setting)) as client:
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert listed["teamos"]["oauthAvailable"] is False
    assert listed["teamos"]["accessKind"] is None


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_two_callers_that_refresh_together_send_one_request_to_notion(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    notion = FakeNotion()
    client = notion.client(_settings())
    key = parse_key(KEY)
    results = await asyncio.gather(
        *(refresh_stored_token(worker_engine, key, client, A, ACCESS) for _ in range(2))
    )
    assert results == [ACCESS_2, ACCESS_2]
    assert len(notion.requests) == 1  # the advisory lock made the second caller wait and reuse
    assert _current(migrated_url)["refresh_token"] == REFRESH_2


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_the_refresh_logs_refreshed_then_reused_and_no_token_value(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    client = FakeNotion().client(_settings())
    key = parse_key(KEY)
    with structlog.testing.capture_logs() as logs:
        await refresh_stored_token(worker_engine, key, client, A, ACCESS)
        await refresh_stored_token(worker_engine, key, client, A, ACCESS)
    assert [entry["result"] for entry in logs] == ["refreshed", "reused"]
    assert not any(v in repr(logs) for v in (ACCESS, ACCESS_2, REFRESH, REFRESH_2))


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_failed_save_logs_refresh_not_saved_and_raises(
    worker_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The store statement fails after Notion answered: the database keeps the old pair.
    await _seed_oauth(worker_engine, migrated_url)
    monkeypatch.setattr(oauth_tokens, "_STORE", text("SELECT 1 / 0"))
    notion = FakeNotion()
    with structlog.testing.capture_logs() as logs:
        with pytest.raises(SQLAlchemyError):
            await refresh_stored_token(
                worker_engine, parse_key(KEY), notion.client(_settings()), A, ACCESS
            )
    assert [entry["result"] for entry in logs] == ["refresh_not_saved"]
    assert len(notion.requests) == 1
    assert _current(migrated_url)["refresh_token"] == REFRESH


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_store_that_returns_false_logs_refresh_not_saved_and_never_refreshed(
    worker_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    monkeypatch.setattr(oauth_tokens, "_STORE", text("SELECT false"))
    with structlog.testing.capture_logs() as logs:
        token = await refresh_stored_token(
            worker_engine, parse_key(KEY), FakeNotion().client(_settings()), A, ACCESS
        )
    assert token == ACCESS_2
    assert [entry["result"] for entry in logs] == ["refresh_not_saved"]


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_an_access_replaced_by_an_api_key_ends_the_run_without_a_notion_call(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_row(migrated_url, A, "api_key", {"secret": "synthetic-key-2"})
    notion = FakeNotion()
    with pytest.raises(SourceAccessEnded):
        await refresh_stored_token(
            worker_engine, parse_key(KEY), notion.client(_settings()), A, ACCESS
        )
    assert notion.requests == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_an_oauth_row_without_a_refresh_token_ends_the_access(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_row(migrated_url, A, "oauth", {"access_token": ACCESS_2})
    notion = FakeNotion()
    with pytest.raises(SourceAccessEnded):
        await refresh_stored_token(
            worker_engine, parse_key(KEY), notion.client(_settings()), A, ACCESS
        )
    assert notion.requests == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-068")
async def test_req096_the_state_goes_with_the_session_at_logout(
    app_engine: AsyncEngine, migrated_url: str, web_session: None
) -> None:
    await _start(_app(app_engine))
    assert len(_stored(migrated_url, "SELECT 1 FROM app.oauth_state")) == 1
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(text("SELECT app.session_delete(:h)"), {"h": hash_session_id(SESSION)})
    owner.dispose()
    assert _stored(migrated_url, "SELECT 1 FROM app.oauth_state") == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_the_worker_factory_wires_the_refresh_for_oauth_access(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(worker_engine, migrated_url)
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'notion', CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"projectsDatabaseId": "a" * 32})},
        )
    owner.dispose()
    notion = FakeNotion()
    settings = _settings()
    open_connector = make_open_connector(
        worker_engine, settings, oauth_client=notion.client(settings)
    )
    with respx.mock(base_url="https://api.notion.com") as router:
        route = router.post("/v1/search")
        route.side_effect = [httpx.Response(401), httpx.Response(200, json={"results": []})]
        router.get(url__regex=r"/v1/databases/.*").respond(200, json={"object": "database"})
        async with open_connector(A, "notion") as connector:
            check = await connector.check_access()
    assert check.ok
    assert route.calls.last.request.headers["authorization"] == f"Bearer {ACCESS_2}"
    assert len(notion.requests) == 1
    assert _current(migrated_url)["access_token"] == ACCESS_2


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_the_worker_factory_refreshes_an_expiring_token_before_the_first_call(
    worker_engine: AsyncEngine, migrated_url: str
) -> None:
    now = datetime(2030, 1, 1, tzinfo=UTC)
    values = {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "expires_at": (now + timedelta(minutes=1)).isoformat(),
    }
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'notion', :b, 'oauth')"
            ),
            {"t": A, "b": seal(parse_key(KEY), A, "notion", values)},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'notion', CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"projectsDatabaseId": "a" * 32})},
        )
    owner.dispose()
    notion = FakeNotion()
    settings = _settings()
    open_connector = make_open_connector(
        worker_engine, settings, oauth_client=notion.client(settings), now=lambda: now
    )
    with respx.mock(base_url="https://api.notion.com") as router:
        route = router.post("/v1/search").respond(200, json={"results": []})
        router.get(url__regex=r"/v1/databases/.*").respond(200, json={"object": "database"})
        async with open_connector(A, "notion") as connector:
            assert (await connector.check_access()).ok
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {ACCESS_2}"}
    assert len(notion.requests) == 1


@pytest.mark.req("REQ-096")
async def test_req096_the_refresh_does_not_use_a_429_retry() -> None:
    bearer = FakeBearer(ACCESS, [ACCESS_2])
    answers = [httpx.Response(429, headers={"Retry-After": "0"})] * 5
    answers += [httpx.Response(401), httpx.Response(200, json={})]
    with respx.mock(base_url="https://api.notion.com") as router:
        route = router.get("/v1/users/me")
        route.side_effect = answers
        budget = RequestBudget(limit=100, window_seconds=60)
        async with SourceClient(
            "notion", "https://api.notion.com", budget, refresh_bearer=bearer
        ) as client:
            assert (await client.get("/v1/users/me")).status_code == 200
        assert route.call_count == 7
