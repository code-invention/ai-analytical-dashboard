"""HubSpot sign-in through the API: start, callback and the connection test (AIAD-505).

The token endpoint is a fake (httpx mock transport), HubSpot is a respx mock, and the provider
entry is enabled by the test. All values are synthetic. These tests need the database.
"""

import json

import httpx
import pytest
import respx
import structlog
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY, A, _client, _stored
from admin.test_notion_oauth import ACCESS, CODE, REFRESH, web_session
from admin.test_oauth_routes import VERIFIER_SQL, _app, _callback, _enable, _settings, _start
from aiad.sync.credentials import parse_key, unseal
from aiad.sync.oauth_tokens import OAuthClient

__all__ = ["web_session"]  # the fixture of the Notion tests, used by name

STORED = "SELECT kind, ciphertext FROM app.connector_credential WHERE source = 'hubspot'"
SCOPES = "oauth crm.objects.owners.read crm.objects.companies.read crm.objects.deals.read"


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-006")
async def test_req097_start_for_hubspot_asks_for_the_four_scopes_without_pkce(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "hubspot")
    location = await _start(_app(app_engine, _settings("hubspot")), "hubspot")
    assert (location.host, location.path) == ("app.hubspot.com", "/oauth/authorize")
    assert location.params["scope"] == SCOPES
    assert "code_challenge" not in location.params
    assert _stored(migrated_url, VERIFIER_SQL) == [(None,)]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-070")
async def test_req097_an_approved_hubspot_sign_in_stores_sealed_tokens_and_the_test_names_data(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "hubspot")
    bodies: list[str] = []

    def token_endpoint(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content.decode())
        return httpx.Response(
            200, json={"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 1800}
        )

    app = _app(app_engine, _settings("hubspot"))
    app.state.oauth_clients = {
        "hubspot": OAuthClient(app.state.settings, "hubspot", httpx.MockTransport(token_endpoint))
    }
    state = (await _start(app, "hubspot")).params["state"]
    with structlog.testing.capture_logs() as logs:
        response = await _callback(app, "hubspot", code=CODE, state=state)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=hubspot&step=2"
    assert f"code={CODE}" in bodies[0]
    [(kind, blob)] = _stored(migrated_url, STORED)
    assert kind == "oauth"
    assert unseal(parse_key(KEY), A, "hubspot", bytes(blob))["access_token"] == ACCESS
    with respx.mock(base_url="https://api.hubapi.com") as router:
        route = router.get(url__regex=r"/crm/v3/(owners|objects/companies|objects/deals)").respond(
            200, json={"results": []}
        )
        async with _client(app) as client:
            tested = await client.post("/api/admin/connectors/hubspot/test")
    body = tested.json()
    assert body["ok"] is True
    assert (
        body["message"] == "HubSpot accepted the token. AIAD can read owners, companies and deals."
    )
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {ACCESS}"}
    everything = response.text + tested.text + repr(logs) + json.dumps(body)
    assert not any(secret in everything for secret in (CODE, ACCESS, REFRESH))
