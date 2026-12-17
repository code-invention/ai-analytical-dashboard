"""Jira with an OAuth access: the gateway, the site list and the host rules (AIAD-507, REQ-097).

No database: the access is a fake bearer and the provider is a respx mock. All values are
synthetic.
"""

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import httpx
import pytest
import respx

from aiad.admin.connectors import ConfigBody, ConnectBody, _form_errors, _new_config
from aiad.sync.budget import RequestBudget
from aiad.sync.connector_config import parse_config
from aiad.sync.factories import FACTORIES, ConnectorSetup, _open, jira_sites
from aiad.sync.http import InvalidBaseUrlError, SourceClient, validate_base_url
from connectors.jira.test_jira import USER, issue, make_responder
from sync.bearer import FakeBearer

CLOUD = "0a1b2c3d-1111-2222-3333-444455556666"
OTHER = "9f8e7d6c-1111-2222-3333-444455556666"
GATEWAY = "https://api.atlassian.com"
PREFIX = f"/ex/jira/{CLOUD}"
SITE = "https://synthetic.atlassian.net"
OLD, NEW = "-".join(("test", "access", "old")), "-".join(("test", "access", "new"))
SITES = "/oauth/token/accessible-resources"


def _budget() -> RequestBudget:
    return RequestBudget(limit=10_000, window_seconds=60)


def _oauth_setup(config: dict[str, Any] | None = None) -> ConnectorSetup:
    return ConnectorSetup(
        "jira",
        "",
        {"access_token": OLD, "refresh_token": "-".join(("test", "refresh"))},
        _budget(),
        {"projects": ["ABC"], "cloudId": CLOUD, "baseUrl": SITE} if config is None else config,
        for_sync=False,
        refresh_bearer=FakeBearer(OLD, [NEW]),
    )


def _strip_prefix(
    data: dict[str, list[dict[str, Any]]],
) -> Callable[[httpx.Request], httpx.Response]:
    respond = make_responder(data)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.startswith(PREFIX + "/"), request.url.path
        path = request.url.path[len(PREFIX) :]
        return respond(httpx.Request(request.method, request.url.copy_with(path=path)))

    return handler


async def _everything(setup: ConnectorSetup, router: respx.MockRouter) -> list[Any]:
    async with FACTORIES["jira"](setup) as connector:
        records = [r async for page in connector.backfill(None) for r in page.records]
    assert router.calls.call_count > 0
    return sorted((r.entity, r.source_id, r.payload) for r in records)


@pytest.mark.req("REQ-004")
@pytest.mark.req("REQ-010")
@pytest.mark.req("REQ-097")
async def test_req097_an_oauth_sync_calls_the_gateway_and_stores_what_the_token_path_stores() -> (
    None
):
    data = {"ABC": [issue(2, "ABC")]}
    with respx.mock(base_url=GATEWAY, assert_all_called=False) as gateway:
        gateway.route().mock(side_effect=_strip_prefix(data))
        via_oauth = await _everything(_oauth_setup(), gateway)
        hosts = {c.request.url.host for c in gateway.calls}
        paths = [c.request.url.path for c in gateway.calls]
    assert hosts == {"api.atlassian.com"}
    assert all(p.startswith(f"{PREFIX}/") for p in paths)
    assert any(p == f"{PREFIX}/rest/agile/1.0/board" for p in paths)  # boards and sprints too
    assert any(p.startswith(f"{PREFIX}/rest/api/3/") for p in paths)
    token_setup = replace(
        _oauth_setup(),
        base_url=SITE,
        credentials={"secret": "synthetic-key", "account": "svc@example.test"},
        refresh_bearer=None,
    )
    with respx.mock(base_url=SITE, assert_all_called=False) as site:
        site.route().mock(side_effect=make_responder(data))
        via_token = await _everything(token_setup, site)
        assert site.calls[0].request.headers["authorization"].startswith("Basic ")
    assert via_oauth == via_token
    assert USER["accountId"] in repr(via_oauth)


@pytest.mark.req("REQ-097")
async def test_req097_an_oauth_access_without_a_chosen_site_sends_no_request() -> None:
    with respx.mock(assert_all_called=False) as router:
        with pytest.raises(ValueError, match="cloud ID"):
            async with FACTORIES["jira"](_oauth_setup({"projects": ["ABC"]})):
                pass
    assert router.calls.call_count == 0


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-097")
async def test_req039_the_agent_lookup_opens_the_gateway_with_an_oauth_access() -> None:
    credentials = {"access_token": OLD, "refresh_token": "r"}
    config = {"projects": ["ABC"], "cloudId": CLOUD, "baseUrl": SITE}
    setup = ("t", "jira", credentials, config)

    async def none() -> frozenset[str]:
        return frozenset()

    with respx.mock(base_url=GATEWAY, assert_all_called=False) as router:
        router.route().mock(side_effect=_strip_prefix({"ABC": [issue(2, "ABC")]}))
        async with _open(
            _settings(), {}, setup, none, refresh_bearer=FakeBearer(OLD, [])
        ) as connector:
            answer = await connector.live_lookup("comments", "ABC-2")
        calls = list(router.calls)
    assert answer
    assert {c.request.url.host for c in calls} == {"api.atlassian.com"}
    assert all(c.request.url.path.startswith(f"{PREFIX}/rest/api/3/") for c in calls)


def _settings() -> Any:
    from aiad.config import Settings

    return Settings(aiad_env="dev")


# --- the site list ---


def _sites_route(router: respx.MockRouter, rows: list[Any]) -> respx.Route:
    return router.get(SITES).respond(200, json=rows)


@pytest.mark.req("REQ-097")
async def test_req097_the_site_list_keeps_id_and_address_and_drops_name_and_avatar() -> None:
    rows = [
        {"id": CLOUD, "url": SITE, "name": "Synthetic Org", "avatarUrl": "x", "scopes": ["a"]},
        {"id": OTHER, "url": "https://other.atlassian.net/"},
    ]
    with respx.mock(base_url=GATEWAY) as router:
        route = _sites_route(router, rows)
        sites = await jira_sites(_budget(), token=NEW)
    assert sites == [(CLOUD, SITE), (OTHER, "https://other.atlassian.net")]
    assert route.calls[0].request.headers["authorization"] == f"Bearer {NEW}"
    assert "Synthetic Org" not in repr(sites)


@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-097")
async def test_req068_an_entry_with_a_bad_id_or_a_host_outside_atlassian_net_is_dropped() -> None:
    rows = [
        {"id": CLOUD + "\n", "url": SITE},
        {"id": "../../x", "url": SITE},
        {"id": 7, "url": SITE},
        {"id": OTHER, "url": "https://api.atlassian.com"},
        {"id": OTHER, "url": "http://synthetic.atlassian.net"},
        {"id": OTHER, "url": "https://evil.example"},
        {"id": OTHER},
        "text",
        {"id": CLOUD, "url": SITE},
    ]
    with respx.mock(base_url=GATEWAY) as router:
        _sites_route(router, rows)
        assert await jira_sites(_budget(), token=NEW) == [(CLOUD, SITE)]


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-070")
async def test_req097_the_site_list_refreshes_once_after_a_401() -> None:
    bearer = FakeBearer(OLD, [NEW])
    with respx.mock(base_url=GATEWAY) as router:
        route = router.get(SITES)
        route.side_effect = [
            httpx.Response(401),
            httpx.Response(200, json=[{"id": CLOUD, "url": SITE}]),
        ]
        sites = await jira_sites(_budget(), bearer=bearer)
    assert sites == [(CLOUD, SITE)]
    assert [c.request.headers["authorization"] for c in route.calls] == [
        f"Bearer {OLD}",
        f"Bearer {NEW}",
    ]
    assert bearer.refused == [OLD]
    assert OLD not in repr(sites) + NEW


# --- the host rules ---


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(
    "url",
    [GATEWAY, f"{GATEWAY}{PREFIX}", "https://synthetic.atlassian.net.evil.example"],
)
def test_req068_a_request_supplied_address_never_allows_the_gateway(url: str) -> None:
    with pytest.raises(InvalidBaseUrlError):
        validate_base_url("jira", url)
    body = ConnectBody.model_validate(
        {"baseUrl": url, "secret": "synthetic-key", "account": "svc@example.test"}
    )
    errors, _ = _form_errors("jira", body)
    assert [e["field"] for e in errors] == ["baseUrl"]


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(
    "gateway",
    [
        "https://api.atlassian.com/ex/jira/..",
        f"{GATEWAY}{PREFIX}/",
        f"{GATEWAY}{PREFIX}/extra",
        f"{GATEWAY}:444",
        f"http://api.atlassian.com{PREFIX}",
        "https://api.atlassian.com.evil.example",
        f"{GATEWAY}/ex/jira/{CLOUD}\n",
        f"{GATEWAY}/ex/jira/{'-' * 36}",
    ],
)
def test_req068_the_client_takes_only_the_two_gateway_forms(gateway: str) -> None:
    with pytest.raises(InvalidBaseUrlError):
        SourceClient("jira", "", _budget(), gateway=gateway)


@pytest.mark.req("REQ-068")
def test_req068_no_other_source_takes_the_gateway() -> None:
    with pytest.raises(InvalidBaseUrlError):
        SourceClient("moco", "", _budget(), gateway=GATEWAY)


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize("cloud_id", [OTHER, CLOUD])
def test_req068_a_well_formed_cloud_id_passes_the_form_check(cloud_id: str) -> None:
    assert _new_config("jira", ConfigBody(cloudId=cloud_id)) == {"cloudId": cloud_id}
    assert parse_config("jira", {"cloudId": cloud_id}).cloudId == cloud_id


@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(
    "cloud_id",
    [
        "",
        "x",
        CLOUD.upper(),
        CLOUD + "\n",
        CLOUD + "0",
        "../" + CLOUD[3:],
        CLOUD[:-1] + "/",
        # 36 characters of the right set that are not a UUID.
        "-" * 36,
        CLOUD.replace("-", "0"),
        CLOUD[:8] + "0" + CLOUD[9:13] + "-" + CLOUD[14:],
    ],
)
def test_req068_a_cloud_id_of_the_wrong_form_is_refused_before_a_path_or_the_config(
    cloud_id: str,
) -> None:
    assert _new_config("jira", ConfigBody(cloudId=cloud_id)) == "The cloud ID is invalid."
    with pytest.raises(ValueError, match="cloudId"):
        parse_config("jira", {"cloudId": cloud_id})


@pytest.mark.req("REQ-097")
def test_req097_only_jira_takes_a_cloud_id_key() -> None:
    assert (
        _new_config("asana", ConfigBody(cloudId=CLOUD)) == "A key does not belong to this source."
    )
