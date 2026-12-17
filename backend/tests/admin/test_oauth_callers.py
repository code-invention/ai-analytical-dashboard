"""The API connection test, the dialog lists and the live lookup refresh an OAuth access (AIAD-468).

The Notion API and its token endpoint are fakes. The values are plainly fake.
"""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
import structlog
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY, A, _client
from admin.test_notion_oauth import (
    ACCESS,
    ACCESS_2,
    CLIENT_ID,
    CLIENT_PW,
    REFRESH,
    REFRESH_2,
    FakeNotion,
    _app,
    _current,
    _seed_oauth,
    _settings,
)
from aiad.agent.tools.live_lookup import UNAVAILABLE, ConnectorLiveSource, _lookup
from aiad.sync.credentials import parse_key, seal
from aiad.sync.factories import make_agent_open_connector
from aiad.sync.oauth_tokens import OAuthAccess, OAuthClient, SourceAccessEnded
from aiad.tenancy.context import TenantContext

NOTION = "https://api.notion.com"
TEST = "/api/admin/connectors/teamos/test"
DATABASES = "/api/admin/connectors/teamos/databases"
JIRA_SITE = "https://synthetic.atlassian.net"
JIRA_CLOUD = "0a1b2c3d-1111-2222-3333-444455556666"
JIRA_GATEWAY = f"https://api.atlassian.com/ex/jira/{JIRA_CLOUD}"
JIRA_PROJECTS = "/api/admin/connectors/jira/projects"
MANAGEMENT = TenantContext(A, "u-2", ("management",))
SECRETS = (ACCESS, ACCESS_2, REFRESH, REFRESH_2)


def _search(router: respx.MockRouter, first: int) -> respx.Route:
    route = router.post("/v1/search")
    route.side_effect = [
        httpx.Response(first),
        httpx.Response(200, json={"results": [], "has_more": False}),
    ]
    return route


def _projects_database(migrated_url: str) -> None:
    """A sync-style config row: the agent opens the connector as a sync does."""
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


async def _post(app: object, path: str) -> httpx.Response:
    async with _client(app) as client:  # type: ignore[arg-type]
        return await client.post(path)


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_the_connection_test_refreshes_once_after_a_401_and_passes(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    notion = FakeNotion()
    app = _app(app_engine, notion)  # before the capture: create_app configures structlog again
    with respx.mock(base_url=NOTION) as router, structlog.testing.capture_logs() as logs:
        route = _search(router, 401)
        response = await _post(app, TEST)
    assert response.json()["ok"] is True
    assert route.calls.last.request.headers["authorization"] == f"Bearer {ACCESS_2}"
    assert len(notion.requests) == 1
    assert _current(migrated_url)["refresh_token"] == REFRESH_2
    assert not any(v in response.text + repr(logs) for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-090")
async def test_req090_a_refresh_that_ends_with_invalid_grant_is_access_ended(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    notion = FakeNotion(lambda _: httpx.Response(400, json={"error": "invalid_grant"}))
    with respx.mock(base_url=NOTION) as router:
        _search(router, 401)
        response = await _post(_app(app_engine, notion), TEST)
    body = response.json()
    assert body["failureClass"] == "access_ended"
    assert body["message"] == "The Notion access ended. Connect Notion again."
    assert not any(v in response.text for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_the_connection_test_refreshes_an_expiring_token_first(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    values = {
        "access_token": ACCESS,
        "refresh_token": REFRESH,
        "expires_at": (datetime.now(UTC) + timedelta(minutes=1)).isoformat(),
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
    owner.dispose()
    notion = FakeNotion()
    with respx.mock(base_url=NOTION) as router:
        route = router.post("/v1/search").respond(200, json={"results": []})
        response = await _post(_app(app_engine, notion), TEST)
    assert response.json()["ok"] is True
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {ACCESS_2}"}


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_the_database_list_loads_after_one_refresh(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    notion = FakeNotion()
    with respx.mock(base_url=NOTION) as router:
        route = _search(router, 401)
        async with _client(_app(app_engine, notion)) as client:
            response = await client.get(DATABASES)
    assert response.status_code == 200
    assert response.json()["databases"] == []
    assert route.call_count == 2
    assert len(notion.requests) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-097")
async def test_req096_the_jira_project_list_loads_after_one_refresh(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    values = {"access_token": ACCESS, "refresh_token": REFRESH}
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'jira', :b, 'oauth')"
            ),
            {"t": A, "b": seal(parse_key(KEY), A, "jira", values)},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'jira', CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"baseUrl": JIRA_SITE, "cloudId": JIRA_CLOUD})},
        )
    owner.dispose()
    app = _app(
        app_engine,
        jira_oauth_client_id=CLIENT_ID,
        jira_oauth_client_secret=SecretStr(CLIENT_PW),
        jira_oauth_redirect_uri="https://dev.example.test/api/admin/connectors/jira/oauth/callback",
    )
    refreshes: list[dict[str, str]] = []

    def token_endpoint(request: httpx.Request) -> httpx.Response:
        refreshes.append(json.loads(request.content))
        return httpx.Response(200, json={"access_token": ACCESS_2, "refresh_token": REFRESH_2})

    app.state.oauth_clients = {
        "jira": OAuthClient(app.state.settings, "jira", httpx.MockTransport(token_endpoint))
    }
    listed = {"values": [{"key": "SYN", "name": "Synthetic Project"}], "isLast": True}
    with respx.mock(base_url=JIRA_GATEWAY) as router:
        route = router.get("/rest/api/3/project/search")
        route.side_effect = [httpx.Response(401), httpx.Response(200, json=listed)]
        async with _client(app) as client:
            response = await client.get(JIRA_PROJECTS)
    assert response.status_code == 200
    assert response.json() == [
        {"key": "SYN", "name": "Synthetic Project", "selected": False, "selectable": True}
    ]
    sent = [call.request.headers["authorization"] for call in route.calls]
    assert sent == [f"Bearer {ACCESS}", f"Bearer {ACCESS_2}"]
    assert [body["refresh_token"] for body in refreshes] == [REFRESH]
    assert not any(v in response.text for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_management_user_refreshes_through_the_agent_read_and_the_store(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    _projects_database(migrated_url)
    notion = FakeNotion()
    settings = _settings()
    bind = make_agent_open_connector(app_engine, settings, oauth_client=notion.client(settings))
    with respx.mock(base_url=NOTION) as router:
        route = _search(router, 401)
        router.get(url__regex=r"/v1/databases/.*").respond(200, json={"object": "database"})
        async with bind(MANAGEMENT)(A, "notion") as connector:
            check = await connector.check_access()
    assert check.ok
    assert route.calls.last.request.headers["authorization"] == f"Bearer {ACCESS_2}"
    assert _current(migrated_url)["refresh_token"] == REFRESH_2


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_management_lookup_answers_not_available_when_the_refresh_fails(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    _projects_database(migrated_url)
    notion = FakeNotion(lambda _: httpx.Response(400, json={"error": "invalid_grant"}))
    settings = _settings()
    bind = make_agent_open_connector(app_engine, settings, oauth_client=notion.client(settings))
    live = ConnectorLiveSource(bind(MANAGEMENT), A, "notion")
    with respx.mock(base_url=NOTION) as router, structlog.testing.capture_logs() as logs:
        router.route().respond(401)
        answer = await _lookup(live, "teamos", "page", "a" * 32)
    assert answer == UNAVAILABLE
    assert _current(migrated_url)["refresh_token"] == REFRESH  # the stored tokens stay
    assert not any(v in repr(logs) for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_management_access_with_an_old_expiry_refreshes_before_the_call(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await _seed_oauth(app_engine, migrated_url)
    notion = FakeNotion()
    now = datetime(2030, 1, 1, tzinfo=UTC)
    stored = {"access_token": ACCESS, "expires_at": (now + timedelta(minutes=1)).isoformat()}
    access = OAuthAccess(
        app_engine,
        parse_key(KEY),
        notion.client(_settings()),
        A,
        stored,
        lambda: now,
        context=MANAGEMENT,
    )
    assert await access.token() == ACCESS_2
    assert _current(migrated_url)["access_token"] == ACCESS_2


@pytest.mark.integration
@pytest.mark.req("REQ-096")
async def test_req096_a_context_without_a_stored_oauth_row_ends_the_access(
    app_engine: AsyncEngine,
) -> None:
    access = OAuthAccess(
        app_engine,
        parse_key(KEY),
        FakeNotion().client(_settings()),
        A,
        {"access_token": ACCESS},
        context=MANAGEMENT,
    )
    with pytest.raises(SourceAccessEnded):
        await access.refresh(ACCESS)
