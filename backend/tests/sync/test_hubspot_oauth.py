"""HubSpot with an OAuth access: scopes, the connection test, a long sync and the lookup (AIAD-505).

No database: the token store is a scripted fake and HubSpot is a respx mock. Values are synthetic.
"""

import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx
import structlog

from admin.test_oauth_routes import _settings
from aiad.admin import connectors
from aiad.admin.access_messages import message_for
from aiad.agent.tools.live_lookup import UNAVAILABLE, ConnectorLiveSource, _lookup
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector
from aiad.sync.factories import FACTORIES, ConnectorSetup
from aiad.sync.oauth_providers import provider_for
from aiad.sync.oauth_tokens import BearerSource, SourceAccessEnded, authorize_url
from connectors.hubspot.test_hubspot import respond
from sync.bearer import FakeBearer
from sync.oauth_clock import Clock, moved_clock_access

BASE = "https://api.hubapi.com"
OLD, NEW = "-".join(("test", "access", "old")), "-".join(("test", "access", "new"))
START = datetime(2030, 1, 1, tzinfo=UTC)
SCOPES = (
    "oauth",
    "crm.objects.owners.read",
    "crm.objects.companies.read",
    "crm.objects.deals.read",
)
ENDED = "The HubSpot access ended. Connect HubSpot again."


def _setup(bearer: BearerSource | None, *, for_sync: bool = False) -> ConnectorSetup:
    credentials = {"access_token": OLD, "refresh_token": "-".join(("test", "refresh"))}
    if bearer is None:
        credentials = {"secret": "synthetic-key"}
    return ConnectorSetup(
        "hubspot",
        BASE,
        credentials,
        RequestBudget(limit=10_000, window_seconds=60),
        for_sync=for_sync,
        refresh_bearer=bearer,
    )


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-006")
def test_req097_the_sign_in_asks_for_four_scopes_and_no_pkce() -> None:
    assert provider_for("hubspot").scopes == SCOPES
    url = httpx.URL(authorize_url(_settings("hubspot"), "hubspot", "test-state"))
    assert url.params["scope"] == " ".join(SCOPES)
    assert "code_challenge" not in url.params


@pytest.mark.req("REQ-097")
async def test_req097_the_connection_test_with_an_oauth_access_names_owners_companies_deals() -> (
    None
):
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        route = router.route().respond(200, json={"results": []})
        check, error_type = await connectors._run_check(
            FACTORIES["hubspot"], _setup(FakeBearer(OLD, []))
        )
    assert (check.ok, error_type) == (True, None)
    assert check.readable == ("owners", "companies", "deals")
    assert message_for("hubspot", check) == (
        "HubSpot accepted the token. AIAD can read owners, companies and deals."
    )
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {OLD}"}


@pytest.mark.req("REQ-097")
async def test_req097_a_sync_that_runs_longer_than_the_token_lives_refreshes_and_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Clock(START)
    access, refreshed = moved_clock_access(
        monkeypatch,
        clock,
        access=OLD,
        expires_at=START + timedelta(minutes=30),  # a HubSpot access token lives 30 minutes
        new_access=NEW,
        lifetime=timedelta(minutes=30),
    )

    def slow(request: httpx.Request) -> httpx.Response:
        clock.move(timedelta(minutes=12))  # four requests: 48 minutes in all
        return respond(request)

    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        route = router.route().mock(side_effect=slow)
        async with FACTORIES["hubspot"](_setup(access, for_sync=True)) as connector:
            records = [r async for page in connector.backfill(None) for r in page.records]
        sent = [c.request.headers["authorization"] for c in route.calls]
    assert {r.entity for r in records} >= {"owner", "company", "deal"}
    assert clock.now - START > timedelta(minutes=30)
    assert refreshed == [OLD]
    assert sent[0] == f"Bearer {OLD}"
    assert sent[-1] == f"Bearer {NEW}"
    assert OLD not in sent[-1]


class _OpenOnce:
    def __init__(self, bearer: BearerSource | None) -> None:
        self._bearer = bearer

    @asynccontextmanager
    async def __call__(self, tenant_id: str, source: str) -> AsyncIterator[Connector]:
        async with FACTORIES[source](_setup(self._bearer)) as connector:
            yield connector


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("kind", ["contact", "notes", "emails", "activity"])
async def test_req039_the_lookup_with_an_oauth_access_is_not_available_and_sends_nothing(
    kind: str,
) -> None:
    live = ConnectorLiveSource(_OpenOnce(FakeBearer(OLD, [])), "t", "hubspot")
    with respx.mock(assert_all_called=False) as router:
        router.route().respond(200, json={})
        answer = await _lookup(live, "hubspot", kind, "501")
        assert router.calls.call_count == 0
    assert answer == UNAVAILABLE


@pytest.mark.req("REQ-039")
async def test_req039_the_lookup_with_an_api_key_works_as_before() -> None:
    live = ConnectorLiveSource(_OpenOnce(None), "t", "hubspot")
    body: Mapping[str, object] = {"properties": {"firstname": "Synthetic", "email": "a@b.test"}}
    with respx.mock(base_url=BASE) as router:
        route = router.get("/crm/v3/objects/contacts/501").respond(200, json=body)
        answer = await _lookup(live, "hubspot", "contact", "501")
    assert answer != UNAVAILABLE
    assert "Synthetic" in answer
    assert route.calls[0].request.headers["authorization"] == "Bearer synthetic-key"


class _Refused:
    held = OLD

    async def token(self) -> str:
        return OLD

    async def refresh(self, refused: str) -> str:
        raise SourceAccessEnded(f"token {refused} ended")


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-070")
async def test_req090_a_refused_refresh_ends_the_hubspot_access_with_its_text_and_no_token() -> (
    None
):
    with respx.mock(base_url=BASE) as router:
        router.route().respond(401)
        structlog.reset_defaults()
        with structlog.testing.capture_logs() as logs:
            check, error_type = await connectors._run_check(
                FACTORIES["hubspot"], _setup(_Refused())
            )
            response = connectors._result("hubspot", check, error_type)
    assert (check.ok, check.failure_class) == (False, "access_ended")
    assert json.loads(bytes(response.body))["message"] == ENDED
    assert OLD not in bytes(response.body).decode() + repr(logs)
