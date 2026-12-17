"""Remove and replace an OAuth access: the revoke at the provider (AIAD-469, REQ-095 to REQ-099).

The provider endpoints are fakes (httpx mock transport). The test values are plainly fake.
"""

import dataclasses
import json
from typing import Any

import httpx
import pytest
import structlog
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY, OK, A, _client, _Factory, _stored
from admin.test_credentials import _app as _plain_app
from admin.test_notion_oauth import (
    ACCESS,
    ACCESS_2,
    CODE,
    REFRESH,
    REFRESH_2,
    STORED,
    FakeNotion,
    _app,
    _callback,
    _settings,
    _start,
    web_session,  # noqa: F401 - a fixture
)
from aiad.sync.credentials import parse_key, seal, unseal
from aiad.sync.oauth_tokens import OAuthClient

CREDS = "/api/admin/connectors/teamos/credentials"
JIRA_CREDS = "/api/admin/connectors/jira/credentials"
PAUSED = (
    "SELECT config->>'paused' FROM app.connector"
    " WHERE tenant_id = 'code-invention' AND source = '{s}'"
)


def _seed(url: str, source: str, values: dict[str, str]) -> None:
    blob = seal(parse_key(KEY), A, source, values)
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, :s, :b, 'oauth')"
            ),
            {"t": A, "s": source, "b": blob},
        )
    engine.dispose()


def _revoked(notion: FakeNotion) -> list[str]:
    return [
        json.loads(r.content)["token"] for r in notion.requests if r.url.path.endswith("revoke")
    ]


class RevokingNotion(FakeNotion):
    """Answers the revoke call with `status` and a token in `refused` with 401."""

    def __init__(self, status: int = 200, refused: tuple[str, ...] = ()) -> None:
        super().__init__()
        self._status = status
        self._refused = refused

    def client(self, settings: Any) -> OAuthClient:
        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            body = json.loads(request.content)
            if request.url.path.endswith("revoke"):
                return httpx.Response(401 if body["token"] in self._refused else self._status)
            return self._ok(body)

        return OAuthClient(settings, "notion", httpx.MockTransport(handler))


OLD = {"access_token": ACCESS, "refresh_token": REFRESH, "bot_id": "bot-1"}


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-002")
async def test_req096_remove_revokes_at_the_provider_deletes_the_row_and_pauses(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    _seed(migrated_url, "notion", OLD)
    notion = RevokingNotion()
    async with _client(_app(app_engine, notion)) as client:
        response = await client.delete(CREDS)
    assert response.status_code == 204
    assert _revoked(notion) == [ACCESS]
    assert _stored(migrated_url, STORED) == []
    assert _stored(migrated_url, PAUSED.format(s="notion")) == [("true",)]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize("status", [500, 400])
async def test_req095_a_failed_revoke_still_deletes_and_returns_the_warning(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None, status: int
) -> None:
    _seed(migrated_url, "notion", OLD)
    notion = RevokingNotion(status)
    app = _app(app_engine, notion)  # before the capture: create_app configures structlog again
    with structlog.testing.capture_logs() as logs:
        async with _client(app) as client:
            response = await client.delete(CREDS)
    assert response.status_code == 200
    assert "Remove the AIAD connection in Notion under Settings" in response.json()["warning"]
    assert _stored(migrated_url, STORED) == []
    assert [e["result"] for e in logs if e["event"] == "oauth_revoke"]
    assert ACCESS not in repr(logs) + response.text


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_401_refreshes_once_under_the_lock_and_revokes_with_the_new_token(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    _seed(migrated_url, "notion", OLD)

    notion = RevokingNotion(refused=(ACCESS,))
    async with _client(_app(app_engine, notion)) as client:
        response = await client.delete(CREDS)
    assert response.status_code == 204
    assert _revoked(notion) == [ACCESS, ACCESS_2]
    assert [r.url.path for r in notion.requests].count("/v1/oauth/token") == 1
    assert _stored(migrated_url, STORED) == []


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_refresh_with_invalid_grant_sends_no_second_revoke_and_deletes_the_row(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    _seed(migrated_url, "notion", OLD)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("revoke"):
            return httpx.Response(401)
        return httpx.Response(400, json={"error": "invalid_grant"})

    app = _app(app_engine)
    app.state.oauth_clients = {
        "notion": OAuthClient(_settings(), "notion", httpx.MockTransport(handler))
    }
    async with _client(app) as client:
        response = await client.delete(CREDS)
    assert response.status_code == 204
    assert [r.url.path for r in seen].count("/v1/oauth/revoke") == 1
    assert _stored(migrated_url, STORED) == []


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_provider_without_a_revoke_call_deletes_the_row_and_names_the_place(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    _seed(migrated_url, "jira", {"access_token": ACCESS, "refresh_token": REFRESH})
    async with _client(_app(app_engine)) as client:
        response = await client.delete(JIRA_CREDS)
    assert response.status_code == 200
    assert "in your Atlassian account under Connected apps" in response.json()["warning"]
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
    assert _stored(migrated_url, PAUSED.format(s="jira")) == [("true",)]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_an_api_key_removal_calls_no_provider(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'notion', :b, 'api_key')"
            ),
            {"t": A, "b": seal(parse_key(KEY), A, "notion", {"secret": "synthetic-api-token"})},
        )
    engine.dispose()
    notion = RevokingNotion()
    async with _client(_app(app_engine, notion)) as client:
        response = await client.delete(CREDS)
    assert (response.status_code, notion.requests) == (204, [])


# --- replace by a new sign-in (the callback) ---


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.parametrize(("old_bot", "revoked"), [("bot-1", []), ("bot-9", [REFRESH])])
async def test_req096_a_replacement_revokes_the_old_grant_of_another_notion_account_only(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,  # noqa: F811
    old_bot: str,
    revoked: list[str],
) -> None:
    _seed(migrated_url, "notion", {**OLD, "bot_id": old_bot})
    notion = RevokingNotion()
    app = _app(app_engine, notion)
    response = await _callback(app, code=CODE, state=await _start(app))
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=2"
    assert _revoked(notion) == revoked
    [(_, blob)] = _stored(migrated_url, STORED)
    assert unseal(parse_key(KEY), A, "notion", bytes(blob))["bot_id"] == "bot-1"


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_a_failed_revoke_in_a_replacement_keeps_the_new_access(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,  # noqa: F811
) -> None:
    _seed(migrated_url, "notion", {**OLD, "bot_id": "bot-9"})
    notion = RevokingNotion(500)
    app = _app(app_engine, notion)
    with structlog.testing.capture_logs() as logs:
        response = await _callback(app, code=CODE, state=await _start(app))
    # The fixed flag makes the page warn the Admin: the old grant can still be active.
    location = response.headers["location"]
    assert location == "/admin/data-sources?connect=teamos&step=2&revoke=failed"
    [(_, blob)] = _stored(migrated_url, STORED)
    assert unseal(parse_key(KEY), A, "notion", bytes(blob))["refresh_token"] == REFRESH
    assert any(e["event"] == "oauth_revoke" and e["result"] == "unreachable" for e in logs)
    assert REFRESH_2 not in repr(logs)


@pytest.mark.integration
@pytest.mark.req("REQ-099")
async def test_req099_an_entry_with_no_revoke_on_replace_saves_the_new_access_and_sends_no_call(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aiad.sync import oauth_providers

    monkeypatch.setitem(
        oauth_providers.PROVIDERS,
        "notion",
        dataclasses.replace(oauth_providers.PROVIDERS["notion"], revoke_on_replace=False),
    )
    _seed(migrated_url, "notion", {**OLD, "bot_id": "bot-9"})
    notion = RevokingNotion()
    app = _app(app_engine, notion)
    response = await _callback(app, code=CODE, state=await _start(app))
    # The old grant stays active: the page gets the fixed flag for it (ADR-009 item 10).
    assert response.headers["location"] == "/admin/data-sources?connect=teamos&step=2&revoke=none"
    assert _revoked(notion) == []
    [(_, blob)] = _stored(migrated_url, STORED)
    assert unseal(parse_key(KEY), A, "notion", bytes(blob))["bot_id"] == "bot-1"


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize("status", [200, 500])
async def test_req095_an_api_key_replacement_ends_the_old_oauth_access_and_still_saves_the_key(
    app_engine: AsyncEngine, migrated_url: str, clean_rows: None, status: int
) -> None:
    _seed(migrated_url, "notion", OLD)
    notion = RevokingNotion(status)
    app = _plain_app(app_engine, factories={"notion": _Factory(OK)})
    app.state.oauth_clients = {"notion": notion.client(_settings())}
    async with _client(app) as client:
        response = await client.post(
            "/api/admin/connectors/teamos/connect", json={"secret": "synthetic-api-token-0001"}
        )
    body = response.json()
    assert body["ok"] is True
    assert _revoked(notion) == [REFRESH]
    if status == 200:
        assert "warning" not in body
    else:  # the old grant can still be active: the answer says where to remove it
        assert body["warning"].startswith("AIAD saved the new access, but Notion did not confirm")
        assert "Remove the old AIAD connection in Notion under Settings" in body["warning"]
        assert REFRESH not in response.text
    [(kind, blob)] = _stored(migrated_url, STORED)
    assert kind == "api_key"
    assert unseal(parse_key(KEY), A, "notion", bytes(blob)) == {
        "secret": "synthetic-api-token-0001"
    }
