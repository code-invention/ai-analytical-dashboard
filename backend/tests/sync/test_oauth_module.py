"""The shared OAuth module: provider table, token client formats, refresh token rule (AIAD-491).

The token endpoints are fakes (httpx mock transport). The test values are plainly fake.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
import structlog
from pydantic import SecretStr

from aiad.config import Settings
from aiad.sync import oauth_providers, oauth_tokens
from aiad.sync.oauth_providers import PROVIDERS
from aiad.sync.oauth_tokens import (
    OAuthClient,
    OAuthError,
    TokenSet,
    authorize_url,
    oauth_configured,
    token_values,
)

ACCESS = "-".join(("test", "access", "1"))
REFRESH = "-".join(("test", "refresh", "1"))
REFRESH_2 = "-".join(("test", "refresh", "2"))
CLIENT_ID = "test-client-id"
CLIENT_PW = "-".join(("test", "client", "pw"))
REDIRECT = "https://dev.example.test/api/admin/connectors/x/oauth/callback"
SOURCES = sorted(PROVIDERS)
# Fields that identify the approving user: they must reach no stored value and no log line.
PERSON = "Synthetic Person"
MAIL = "synthetic.person@example.test"


def _settings(*sources: str) -> Settings:
    values: dict[str, object] = {
        "aiad_env": "dev",
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
    }
    for source in sources:
        values[f"{source}_oauth_client_id"] = CLIENT_ID
        values[f"{source}_oauth_client_secret"] = SecretStr(CLIENT_PW)
        values[f"{source}_oauth_redirect_uri"] = REDIRECT
    return Settings(**values)  # type: ignore[arg-type]


def _client(
    source: str, answer: Callable[[httpx.Request], httpx.Response]
) -> tuple[OAuthClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return answer(request)

    return OAuthClient(_settings(source), source, httpx.MockTransport(handler)), seen


def _ok(**extra: object) -> Callable[[httpx.Request], httpx.Response]:
    body = {"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 3600, **extra}
    return lambda _: httpx.Response(200, json=body)


def _body(request: httpx.Request) -> dict[str, str]:
    if request.headers["content-type"].startswith("application/json"):
        return dict(json.loads(request.content))
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("grant", ["exchange", "refresh"])
async def test_req097_each_request_has_the_format_of_the_provider_table(
    source: str, grant: str
) -> None:
    provider = PROVIDERS[source]
    client, seen = _client(source, _ok())
    if grant == "exchange":
        await client.exchange_code("test-code", "test-verifier")
    else:
        await client.refresh(REFRESH)
    [request] = seen
    body = _body(request)
    assert str(request.url) == provider.token_url
    json_body = request.headers["content-type"].startswith("application/json")
    assert json_body == (provider.body_encoding == "json")
    if provider.client_auth == "basic":
        assert request.headers["authorization"].startswith("Basic ")
        assert "client_id" not in body and "client_secret" not in body
    else:
        assert "authorization" not in request.headers
        assert (body["client_id"], body["client_secret"]) == (CLIENT_ID, CLIENT_PW)
    if grant == "exchange":
        assert body["grant_type"] == "authorization_code"
        assert (body["code"], body["redirect_uri"]) == ("test-code", REDIRECT)
        assert body["code_verifier"] == "test-verifier"
    else:
        assert (body["grant_type"], body["refresh_token"]) == ("refresh_token", REFRESH)


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", SOURCES)
async def test_req097_a_refresh_without_a_new_refresh_token_keeps_the_stored_one(
    source: str,
) -> None:
    client, _ = _client(source, lambda _: httpx.Response(200, json={"access_token": "test-new"}))
    tokens = await client.refresh(REFRESH)
    assert (tokens.access_token, tokens.refresh_token) == ("test-new", REFRESH)


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("source", SOURCES)
async def test_req099_a_refresh_with_a_new_refresh_token_returns_it(source: str) -> None:
    client, _ = _client(source, _ok(refresh_token=REFRESH_2))
    assert (await client.refresh(REFRESH)).refresh_token == REFRESH_2


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", SOURCES)
async def test_req097_a_code_exchange_without_a_refresh_token_fails_as_invalid_grant(
    source: str,
) -> None:
    client, _ = _client(source, lambda _: httpx.Response(200, json={"access_token": ACCESS}))
    with pytest.raises(OAuthError) as raised:
        await client.exchange_code("test-code")
    assert raised.value.failure == "invalid_grant"


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize(
    ("status", "payload", "failure"),
    [
        (400, {"error": "invalid_grant"}, "invalid_grant"),
        (401, {"error": "invalid_client"}, "invalid_client"),
        (429, {}, "unreachable"),
        (503, {}, "unreachable"),
    ],
)
async def test_req097_the_failure_classes_do_not_change(
    status: int, payload: dict[str, str], failure: str
) -> None:
    client, _ = _client("asana", lambda _: httpx.Response(status, json=payload))
    with pytest.raises(OAuthError) as raised:
        await client.refresh(REFRESH)
    assert raised.value.failure == failure


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-070")
@pytest.mark.parametrize("source", SOURCES)
async def test_req077_the_identity_of_the_approving_user_is_neither_stored_nor_logged(
    source: str,
) -> None:
    identity = {
        "owner": {"type": "user", "user": {"name": PERSON, "email": MAIL}},
        "data": {"gid": "1", "name": PERSON, "email": MAIL},
        "workspace_name": "Synthetic Workspace",
        "name": PERSON,
        "email": MAIL,
    }
    client, _ = _client(source, _ok(**identity))
    with structlog.testing.capture_logs() as logs:
        tokens = await client.exchange_code("test-code")
    stored = json.dumps(token_values(tokens))
    for value in (PERSON, MAIL, "Synthetic Workspace"):
        assert value not in stored
        assert value not in json.dumps(logs, default=str)


@pytest.mark.req("REQ-097")
def test_req097_oauth_is_configured_only_for_the_provider_with_all_three_settings() -> None:
    settings = _settings("notion")
    assert oauth_configured(settings, "notion") is True
    for other in ("asana", "jira", "hubspot"):
        assert oauth_configured(settings, other) is False
    for name, empty in (
        ("client_id", ""),
        ("client_secret", SecretStr("")),
        ("redirect_uri", ""),
    ):
        partial = settings.model_copy(update={f"notion_oauth_{name}": empty})
        assert oauth_configured(partial, "notion") is False
        assert oauth_configured(partial, "hubspot") is False


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", ["jira"])
def test_req097_a_provider_that_is_not_enabled_is_not_configured_with_all_settings(
    source: str,
) -> None:
    assert PROVIDERS[source].enabled is False
    assert oauth_configured(_settings(source), source) is False
    assert PROVIDERS["notion"].enabled is True


@pytest.mark.req("REQ-099")
def test_req099_the_asana_sign_in_is_open_only_with_its_three_settings() -> None:
    assert oauth_configured(_settings("asana"), "asana") is True
    assert oauth_configured(_settings("notion"), "asana") is False
    for name, empty in (
        ("client_id", ""),
        ("client_secret", SecretStr("")),
        ("redirect_uri", ""),
    ):
        partial = _settings("asana").model_copy(update={f"asana_oauth_{name}": empty})
        assert oauth_configured(partial, "asana") is False


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", SOURCES)
def test_req097_the_authorize_url_comes_from_the_table_and_the_setting(source: str) -> None:
    provider = PROVIDERS[source]
    url = httpx.URL(authorize_url(_settings(source), source, "test-state"))
    assert str(url.copy_with(query=None)) == provider.authorize_url
    params = url.params
    assert (params["redirect_uri"], params["client_id"]) == (REDIRECT, CLIENT_ID)
    assert (params["state"], params["response_type"]) == ("test-state", "code")
    assert CLIENT_PW not in str(url)
    assert params.get("scope", "").split() == list(provider.scopes)
    for key, value in provider.authorize_params.items():
        assert params[key] == value


@pytest.mark.req("REQ-097")
def test_req097_an_unknown_source_has_no_provider() -> None:
    with pytest.raises(ValueError, match="no OAuth provider"):
        oauth_providers.provider_for("moco")


@pytest.mark.req("REQ-097")
def test_req097_a_token_set_keeps_the_account_id_only_when_there_is_one() -> None:
    assert "bot_id" not in token_values(TokenSet(ACCESS, REFRESH))
    assert token_values(TokenSet(ACCESS, REFRESH, "acct-1"))["bot_id"] == "acct-1"


@pytest.mark.req("REQ-097")
def test_req097_the_module_has_no_provider_name_or_host_outside_the_table() -> None:
    names = "|".join(["notion", "asana", "jira", "atlassian", "hubspot", "hubapi"])
    code = Path(oauth_tokens.__file__).read_text(encoding="utf-8")
    assert re.search(names, code, re.IGNORECASE) is None


@pytest.mark.req("REQ-097")
def test_req097_the_hubspot_sign_in_is_open_only_with_its_three_settings() -> None:
    # ADR-009, note of 2026-12-22: the flag is on for the check with the registered app (AIAD-505).
    assert PROVIDERS["hubspot"].enabled is True
    assert oauth_configured(_settings("hubspot"), "hubspot") is True
    assert oauth_configured(_settings("notion"), "hubspot") is False
    for name, empty in (
        ("client_id", ""),
        ("client_secret", SecretStr("")),
        ("redirect_uri", ""),
    ):
        partial = _settings("hubspot").model_copy(update={f"hubspot_oauth_{name}": empty})
        assert oauth_configured(partial, "hubspot") is False
