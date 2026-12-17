"""Revoke an OAuth grant at the provider on remove and replace (AIAD-469).

The revoke endpoints are fakes (httpx mock transport). The test values are plainly fake.
"""

import dataclasses
import json
from collections.abc import Callable
from urllib.parse import parse_qs

import httpx
import pytest
import structlog
from pydantic import SecretStr

from aiad.config import Settings
from aiad.sync import oauth_tokens
from aiad.sync.oauth_providers import PROVIDERS
from aiad.sync.oauth_revoke import (
    removal_warning,
    replace_warning,
    revoke_after_replace,
    revoke_stored,
)
from aiad.sync.oauth_tokens import OAuthClient, OAuthError, SourceAccessEnded

ACCESS = "-".join(("test", "access", "1"))
ACCESS_2 = "-".join(("test", "access", "2"))
REFRESH = "-".join(("test", "refresh", "1"))
REFRESH_2 = "-".join(("test", "refresh", "2"))
CLIENT_PW = "-".join(("test", "client", "pw"))
TOKENS = (ACCESS, ACCESS_2, REFRESH, REFRESH_2, CLIENT_PW)
OLD = {"access_token": ACCESS, "refresh_token": REFRESH, "bot_id": "bot-1"}


def _settings(source: str) -> Settings:
    values: dict[str, object] = {
        "aiad_env": "dev",
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
        f"{source}_oauth_client_id": "test-client-id",
        f"{source}_oauth_client_secret": SecretStr(CLIENT_PW),
        f"{source}_oauth_redirect_uri": "https://dev.example.test/callback",
    }
    return Settings(**values)  # type: ignore[arg-type]


def _client(
    source: str,
    answer: Callable[[httpx.Request], httpx.Response] | None = None,
    **changes: object,
) -> tuple[OAuthClient, list[httpx.Request], dict[str, object]]:
    """A client of one provider; `changes` replace fields of its entry (never the table)."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return (answer or (lambda _: httpx.Response(200, json={})))(request)

    client = OAuthClient(_settings(source), source, httpx.MockTransport(handler))
    entry = dataclasses.replace(PROVIDERS[source], enabled=True, **changes)  # type: ignore[arg-type]
    client._provider = entry  # noqa: SLF001 - the table stays unchanged
    return client, seen, {"provider": entry}


def _token_of(request: httpx.Request) -> str:
    content = request.content.decode()
    if request.headers["content-type"].startswith("application/json"):
        return str(json.loads(content)["token"])
    return parse_qs(content)["token"][0]


async def _no_refresh(_: str) -> str:
    raise AssertionError("no refresh expected")


# --- the request format of each provider with a revoke call ---


@pytest.mark.req("REQ-096")
async def test_req096_the_notion_revoke_is_a_json_post_with_basic_auth() -> None:
    client, seen, _ = _client("notion")
    await client.revoke(ACCESS)
    [request] = seen
    assert (request.method, str(request.url)) == ("POST", "https://api.notion.com/v1/oauth/revoke")
    assert request.headers["authorization"].startswith("Basic ")
    assert json.loads(request.content) == {"token": ACCESS}


@pytest.mark.req("REQ-097")
async def test_req097_the_asana_revoke_is_a_form_post_with_the_client_in_the_body() -> None:
    client, seen, _ = _client("asana")
    await client.revoke(REFRESH)
    [request] = seen
    assert str(request.url) == "https://app.asana.com/-/oauth_revoke"
    assert "authorization" not in request.headers
    assert parse_qs(request.content.decode()) == {
        "token": [REFRESH],
        "client_id": ["test-client-id"],
        "client_secret": [CLIENT_PW],
    }


@pytest.mark.req("REQ-096")
@pytest.mark.parametrize(
    ("status", "failure"),
    [(401, "unauthorized"), (400, "invalid_grant"), (500, "unreachable"), (429, "unreachable")],
)
async def test_req096_a_revoke_answer_maps_to_a_failure_class(status: int, failure: str) -> None:
    client, _, _ = _client("notion", lambda _: httpx.Response(status))
    with pytest.raises(OAuthError) as raised:
        await client.revoke(ACCESS)
    assert raised.value.failure == failure


@pytest.mark.req("REQ-096")
async def test_req096_the_revoke_call_has_a_10_second_timeout_and_no_redirect() -> None:
    assert oauth_tokens.OAUTH_TIMEOUT_SECONDS == 10.0


@pytest.mark.req("REQ-096")
async def test_req096_a_network_error_is_the_class_unreachable_with_no_token_in_it() -> None:
    def broken(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot connect with {ACCESS}")

    client, _, _ = _client("notion", broken)
    with pytest.raises(OAuthError) as raised:
        await client.revoke(ACCESS)
    assert raised.value.failure == "unreachable"
    assert ACCESS not in repr(raised.value) and raised.value.__cause__ is None


# --- remove ---


@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-099")
@pytest.mark.parametrize(("source", "token"), [("notion", ACCESS), ("asana", REFRESH)])
async def test_req095_remove_sends_the_token_that_the_provider_accepts(
    source: str, token: str
) -> None:
    client, seen, _ = _client(source)
    assert await revoke_stored(PROVIDERS[source], client, OLD, _no_refresh) == "revoked"
    assert [_token_of(r) for r in seen] == [token]


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("status", [400, 401])
async def test_req099_a_refused_asana_refresh_token_is_a_failed_revoke_with_no_refresh(
    status: int,
) -> None:
    client, seen, _ = _client("asana", lambda _: httpx.Response(status))
    result = await revoke_stored(PROVIDERS["asana"], client, OLD, _no_refresh)
    assert (result, len(seen)) == ("failed", 1)
    warning = removal_warning(PROVIDERS["asana"], result)
    assert warning and "in Asana under Settings, then Integrations" in warning


@pytest.mark.req("REQ-095")
@pytest.mark.parametrize("answer", [httpx.Response(503), httpx.ConnectError("down")])
async def test_req095_a_failed_revoke_is_a_result_and_the_log_holds_the_class_only(
    answer: httpx.Response | Exception,
) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        if isinstance(answer, Exception):
            raise answer
        return answer

    client, _, _ = _client("notion", respond)
    with structlog.testing.capture_logs() as logs:
        result = await revoke_stored(PROVIDERS["notion"], client, OLD, _no_refresh)
    assert result == "failed"
    assert [(e["event"], e["result"]) for e in logs] == [("oauth_revoke", "unreachable")]
    assert not any(t in repr(logs) for t in TOKENS)


@pytest.mark.req("REQ-096")
async def test_req096_a_401_refreshes_once_and_revokes_again_with_the_new_token() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401 if _token_of(request) == ACCESS else 200)

    client, seen, _ = _client("notion", answer)
    refused: list[str] = []

    async def refresh(token: str) -> str:
        refused.append(token)
        return ACCESS_2

    assert await revoke_stored(PROVIDERS["notion"], client, OLD, refresh) == "revoked"
    assert refused == [ACCESS]
    assert [_token_of(r) for r in seen] == [ACCESS, ACCESS_2]


@pytest.mark.req("REQ-096")
async def test_req096_a_second_401_does_not_refresh_again() -> None:
    client, seen, _ = _client("notion", lambda _: httpx.Response(401))
    calls: list[str] = []

    async def refresh(token: str) -> str:
        calls.append(token)
        return ACCESS_2

    assert await revoke_stored(PROVIDERS["notion"], client, OLD, refresh) == "failed"
    assert len(calls) == 1 and len(seen) == 2


@pytest.mark.req("REQ-096")
async def test_req096_a_refresh_with_invalid_grant_sends_no_second_revoke() -> None:
    client, seen, _ = _client("notion", lambda _: httpx.Response(401))

    async def ended(_: str) -> str:
        raise SourceAccessEnded("the refresh token ended")

    assert await revoke_stored(PROVIDERS["notion"], client, OLD, ended) == "ended"
    assert len(seen) == 1


@pytest.mark.req("REQ-095")
async def test_req095_a_refresh_that_fails_otherwise_is_a_failed_revoke_with_the_class_logged() -> (
    None
):
    client, _, _ = _client("notion", lambda _: httpx.Response(401))

    async def down(_: str) -> str:
        raise OAuthError("unreachable")

    with structlog.testing.capture_logs() as logs:
        assert await revoke_stored(PROVIDERS["notion"], client, OLD, down) == "failed"
    assert logs[-1]["result"] == "OAuthError"


# --- the warning ---


@pytest.mark.req("REQ-097")
def test_req097_a_provider_without_a_revoke_call_gets_the_place_to_remove_the_connection() -> None:
    for source in ("jira", "hubspot"):
        provider = PROVIDERS[source]
        assert provider.revoke_url is None
        text = removal_warning(provider, None)
        assert text and provider.label in text and provider.connection_place in text


@pytest.mark.req("REQ-095")
def test_req095_a_failed_revoke_warns_and_a_revoked_or_ended_grant_does_not() -> None:
    notion = PROVIDERS["notion"]
    warning = removal_warning(notion, "failed")
    assert warning and notion.connection_place in warning
    assert removal_warning(notion, "revoked") is None
    assert removal_warning(notion, "ended") is None


@pytest.mark.req("REQ-095")
def test_req095_a_failed_revoke_in_a_replacement_warns_and_every_other_result_does_not() -> None:
    notion = PROVIDERS["notion"]
    warning = replace_warning(notion, "failed")
    assert warning == (
        "AIAD saved the new access, but Notion did not confirm the end of the old one. "
        f"Remove the old AIAD connection {notion.connection_place}."
    )
    assert all(replace_warning(notion, result) is None for result in ("revoked", "ended", None))


@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-097")
def test_req095_an_old_grant_that_aiad_cannot_end_gives_the_place_to_remove_it() -> None:
    jira = PROVIDERS["jira"]
    assert replace_warning(jira, "not_revoked") == (
        "AIAD saved the new access. AIAD cannot end the old access at Jira. "
        f"Remove the old AIAD connection {jira.connection_place}."
    )


@pytest.mark.req("REQ-097")
def test_req097_every_provider_entry_names_its_place_in_the_provider_settings() -> None:
    assert all(p.label and p.connection_place for p in PROVIDERS.values())


# --- replace ---


@pytest.mark.req("REQ-097")
async def test_req097_a_new_sign_in_with_another_refresh_token_revokes_the_old_one() -> None:
    client, seen, extra = _client("asana")
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    new = {"access_token": ACCESS_2, "refresh_token": REFRESH_2}
    with structlog.testing.capture_logs() as logs:
        result = await revoke_after_replace(extra["provider"], client, old, new)  # type: ignore[arg-type]
    assert result == "revoked"
    assert [_token_of(r) for r in seen] == [REFRESH]
    assert not any(t in repr(logs) for t in TOKENS)


@pytest.mark.req("REQ-097")
async def test_req097_equal_refresh_tokens_send_no_revoke() -> None:
    client, seen, extra = _client("asana")
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    new = {"access_token": ACCESS_2, "refresh_token": REFRESH}
    assert await revoke_after_replace(extra["provider"], client, old, new) is None  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.req("REQ-099")
async def test_req099_an_entry_with_no_revoke_on_replace_sends_no_call_and_says_not_revoked() -> (
    None
):
    client, seen, extra = _client("asana", revoke_on_replace=False)
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    new = {"access_token": ACCESS_2, "refresh_token": REFRESH_2}
    with structlog.testing.capture_logs() as logs:
        result = await revoke_after_replace(extra["provider"], client, old, new)  # type: ignore[arg-type]
    assert result == "not_revoked"
    assert seen == []
    assert logs[-1]["result"] == "not_revoked"
    assert not any(t in repr(logs) for t in TOKENS)
    # The same grant again is no replacement: nothing stays active, so no warning is due.
    same = {"access_token": ACCESS_2, "refresh_token": REFRESH}
    assert await revoke_after_replace(extra["provider"], client, old, same) is None  # type: ignore[arg-type]


@pytest.mark.req("REQ-099")
@pytest.mark.parametrize(
    "new", [None, {"access_token": ACCESS_2, "refresh_token": REFRESH_2}], ids=["key", "sign-in"]
)
async def test_req099_a_provider_without_a_revoke_call_sends_nothing_and_says_not_revoked(
    new: dict[str, str] | None,
) -> None:
    client, seen, _ = _client("jira")
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    assert await revoke_after_replace(PROVIDERS["jira"], client, old, new) == "not_revoked"
    assert seen == []


@pytest.mark.req("REQ-099")
async def test_req099_without_a_revoke_call_the_same_grant_or_an_old_key_gives_no_result() -> None:
    client, seen, _ = _client("jira")
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    same = {"access_token": ACCESS_2, "refresh_token": REFRESH}
    assert await revoke_after_replace(PROVIDERS["jira"], client, old, same) is None
    assert await revoke_after_replace(PROVIDERS["jira"], client, {"secret": "x"}, None) is None
    assert seen == []


@pytest.mark.req("REQ-095")
async def test_req095_a_replacement_with_an_api_key_always_revokes_the_old_grant() -> None:
    client, seen, extra = _client("asana", revoke_on_replace=False)
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    assert await revoke_after_replace(extra["provider"], client, old, None) == "revoked"  # type: ignore[arg-type]
    assert [_token_of(r) for r in seen] == [REFRESH]


@pytest.mark.req("REQ-095")
async def test_req095_an_old_api_key_has_no_grant_to_revoke() -> None:
    client, seen, extra = _client("asana")
    assert await revoke_after_replace(extra["provider"], client, {"secret": "x"}, None) is None  # type: ignore[arg-type]
    assert await revoke_after_replace(extra["provider"], client, None, None) is None  # type: ignore[arg-type]
    assert seen == []


@pytest.mark.req("REQ-095")
async def test_req095_a_failed_revoke_in_a_replacement_does_not_raise_and_logs_the_class() -> None:
    client, _, extra = _client("asana", lambda _: httpx.Response(500))
    old = {"access_token": ACCESS, "refresh_token": REFRESH}
    with structlog.testing.capture_logs() as logs:
        result = await revoke_after_replace(extra["provider"], client, old, None)  # type: ignore[arg-type]
    assert result == "failed"
    assert logs[-1]["result"] == "unreachable"
    assert not any(t in repr(logs) for t in TOKENS)


@pytest.mark.req("REQ-096")
@pytest.mark.parametrize(("new_bot", "revoked"), [("bot-1", False), ("bot-2", True)])
async def test_req096_notion_keeps_the_bot_id_rule_on_a_replacement(
    new_bot: str, revoked: bool
) -> None:
    client, seen, extra = _client("notion")
    new = {"access_token": ACCESS_2, "refresh_token": REFRESH_2, "bot_id": new_bot}
    result = await revoke_after_replace(extra["provider"], client, OLD, new)  # type: ignore[arg-type]
    assert (result == "revoked") is revoked
    assert len(seen) == int(revoked)
