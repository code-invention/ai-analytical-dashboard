"""An OAuth access in the API connection test, the dialog lists and the live lookup (AIAD-468).

No database: the access is a fake bearer, the provider is a respx mock with synthetic values.
"""

import json
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any

import httpx
import pytest
import respx
import structlog

from aiad.admin import connectors
from aiad.admin.access_messages import ACCESS_ENDED_MESSAGES, message_for, run_failure
from aiad.sync.access_check import AccessCheck
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector
from aiad.sync.factories import FACTORIES, ConnectorSetup, oauth_access
from aiad.sync.oauth_tokens import OAuthAccess, OAuthClientRejected, SourceAccessEnded
from aiad.tenancy.context import TenantContext
from sync.bearer import FakeBearer

OLD = "-".join(("test", "access", "old"))
NEW = "-".join(("test", "access", "new"))
# Jira with an OAuth access calls the gateway under the prefix of its site (AIAD-507).
CLOUD = "0a1b2c3d-1111-2222-3333-444455556666"
JIRA_SITE = "https://acme.atlassian.net"
HOSTS = {"jira": "https://api.atlassian.com", "hubspot": "https://api.hubapi.com"}
ENDED = {
    "teamos": "The Notion access ended. Connect TeamOS again.",
    "asana": "The Asana access ended. Connect Asana again.",
    "jira": "The Jira access ended. Connect Jira again.",
    "hubspot": "The HubSpot access ended. Connect HubSpot again.",
}


def _setup(source: str, bearer: FakeBearer) -> ConnectorSetup:
    return ConnectorSetup(
        source,
        HOSTS[source],
        {"access_token": OLD, "refresh_token": "-".join(("test", "refresh"))},
        RequestBudget(limit=10_000, window_seconds=60),
        {"cloudId": CLOUD} if source == "jira" else {},
        for_sync=False,
        refresh_bearer=bearer,
    )


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-099")
@pytest.mark.parametrize("source", ["jira", "hubspot"])
async def test_req097_a_401_refreshes_once_and_the_call_goes_again_with_the_new_token(
    source: str,
) -> None:
    bearer = FakeBearer(OLD, [NEW])
    with respx.mock(base_url=HOSTS[source], assert_all_called=False) as router:
        route = router.route().mock(
            side_effect=lambda r: httpx.Response(
                200 if r.headers["authorization"] == f"Bearer {NEW}" else 401, json={}
            )
        )
        async with FACTORIES[source](_setup(source, bearer)) as connector:
            await connector.check_access()
    sent = [c.request.headers["authorization"] for c in route.calls]
    assert sent[0] == f"Bearer {OLD}"
    assert sent[1] == f"Bearer {NEW}"
    assert bearer.refused == [OLD]


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", ["jira", "hubspot"])
async def test_req097_an_expiring_token_is_refreshed_before_the_first_call(source: str) -> None:
    bearer = FakeBearer(OLD, [NEW])
    bearer.expiring = True
    with respx.mock(base_url=HOSTS[source], assert_all_called=False) as router:
        route = router.route().respond(200, json={})
        async with FACTORIES[source](_setup(source, bearer)) as connector:
            await connector.check_access()
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {NEW}"}
    assert bearer.refused == [OLD]


@pytest.mark.req("REQ-097")
async def test_req097_a_stored_api_key_still_sends_basic_auth_and_needs_no_refresh() -> None:
    setup = replace(
        _setup("jira", FakeBearer(OLD, [])),
        base_url=JIRA_SITE,
        config={},
        credentials={"secret": "synthetic-key", "account": "svc"},
        refresh_bearer=None,
    )
    with respx.mock(base_url=JIRA_SITE, assert_all_called=False) as router:
        route = router.route().respond(200, json={})
        async with FACTORIES["jira"](setup) as connector:
            await connector.check_access()
    assert route.calls[0].request.headers["authorization"].startswith("Basic ")


@pytest.mark.req("REQ-096")
async def test_req096_only_credentials_with_a_refresh_token_get_an_access() -> None:
    engine: Any = None
    settings: Any = None
    assert oauth_access(engine, settings, b"", "t", "notion", {"secret": "synthetic-key"}) is None
    context = TenantContext("t", "u-1", ("management",))
    stored = {"access_token": OLD, "refresh_token": "r"}
    access = oauth_access(engine, settings, b"", "t", "notion", stored, context=context)
    assert isinstance(access, OAuthAccess)
    assert access.held == OLD


def _check_with(error: Exception) -> Awaitable[tuple[AccessCheck, str | None]]:
    @asynccontextmanager
    async def factory(_: ConnectorSetup) -> AsyncIterator[Connector]:
        raise error
        yield  # pragma: no cover

    return connectors._run_check(factory, _setup("hubspot", FakeBearer(OLD, [])))


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize("source", sorted(ENDED))
def test_req090_the_access_ended_text_of_each_source(source: str) -> None:
    assert ACCESS_ENDED_MESSAGES == ENDED
    check = AccessCheck(False, "access_ended", None, ())
    assert message_for(source, check) == ENDED[source]
    if source != "asana":  # the Asana card comes with its own Admin API task
        assert run_failure(source, "SourceAccessEnded") == ("access_ended", ENDED[source])


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-070")
async def test_req090_a_refresh_that_ends_the_access_is_a_failed_test_with_no_token() -> None:
    structlog.reset_defaults()
    with structlog.testing.capture_logs() as logs:
        check, error_type = await _check_with(SourceAccessEnded(f"token {OLD} ended"))
        response = connectors._result("hubspot", check, error_type)
    assert (check.ok, check.failure_class) == (False, "access_ended")
    body = json.loads(bytes(response.body))
    assert body["message"] == ENDED["hubspot"]
    assert OLD not in bytes(response.body).decode() + repr(logs)


@pytest.mark.req("REQ-090")
async def test_req090_a_refused_client_is_access_rejected_not_unreachable() -> None:
    check, _ = await _check_with(OAuthClientRejected("the client was refused"))
    assert check.failure_class == "access_rejected"
