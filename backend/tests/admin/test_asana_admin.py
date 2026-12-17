"""Asana in the Admin API: connect, live lists, saved selection (AIAD-497, REQ-098)."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import respx
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials
from admin.test_credentials import API_TOKEN, KEY, OK, A, B, _app, _client, _Factory, _stored
from aiad.admin.access_messages import message_for
from aiad.admin.connectors import ConfigBody, _new_config
from aiad.admin.sync_overview import OFFERED_SOURCES
from aiad.connectors.asana.connector import AsanaConnector
from aiad.sync.access_check import AccessCheck
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector
from aiad.sync.credentials import parse_key, unseal
from aiad.sync.factories import ConnectorSetup
from aiad.sync.http import SOURCE_HOSTS, RateLimitedError, SourceClient
from sync.fake import FakeConnector

ASANA = "/api/admin/connectors/asana"
WORKSPACE, OTHER_WORKSPACE, P1, P2, P3 = "9001", "9002", "1001", "1002", "1003"
AUDIT = "SELECT tool_name FROM app.audit_event WHERE step_type = 'admin_change' ORDER BY tool_name"
JOBS = "SELECT payload FROM app.job WHERE kind = 'sync.reconcile'"
CONFIG = "SELECT config FROM app.connector WHERE tenant_id = '{t}' AND source = 'asana'"


class _Lists(FakeConnector):
    def __init__(self, error: Exception | None = None) -> None:
        super().__init__("asana")
        self.error = error
        self.asked: list[str] = []

    async def list_workspaces(self) -> list[tuple[str, str]]:
        if self.error:
            raise self.error
        return [(WORKSPACE, "Synthetic Workspace")]

    async def list_projects(self, workspace: str) -> list[tuple[str, str]]:
        self.asked.append(workspace)
        if self.error:
            raise self.error
        return [(P1, "Synthetic One"), (P2, "Synthetic Two")]


def _lists(connector: _Lists) -> Any:
    @asynccontextmanager
    async def factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
        yield connector

    return factory


# --- no database ---


@pytest.mark.req("REQ-098")
def test_req098_the_overview_and_the_admin_api_offer_asana() -> None:
    from aiad.admin.connectors import API_SOURCES

    assert SOURCE_HOSTS["asana"] == ("app.asana.com",)
    assert "asana" in OFFERED_SOURCES
    assert set(API_SOURCES) == {"moco", "jira", "teamos", "hubspot", "asana"}


@pytest.mark.req("REQ-090")
def test_req090_the_asana_failure_text_names_the_token_in_plain_words() -> None:
    rejected = message_for("asana", AccessCheck(False, "access_rejected", None, ()))
    assert rejected == "Asana did not accept the token. Copy the whole token again from Asana."
    missing = message_for("asana", AccessCheck(False, "permission_missing", "projects", ()))
    assert (
        missing
        == "The token works, but it cannot read projects. Use an account token with read access."
    )


@pytest.mark.req("REQ-091")
@pytest.mark.parametrize(
    "body",
    [
        {"workspaceGid": "abc"},
        {"workspaceGid": ""},
        {"projects": []},
        {"projects": ["1001", "PRJ"]},
        {"projects": ["10 01"]},
        {"sprintField": "customfield_10020"},
        {"projectsDatabaseId": "a" * 32},
    ],
)
def test_req091_the_asana_selection_refuses_a_wrong_key_an_empty_list_or_a_bad_id(
    body: dict[str, Any],
) -> None:
    assert isinstance(_new_config("asana", ConfigBody(**body)), str)


@pytest.mark.req("REQ-091")
def test_req091_the_asana_selection_keeps_ids_without_duplicates() -> None:
    body = ConfigBody(workspaceGid=WORKSPACE, projects=[P2, P1, P2])
    assert _new_config("asana", body) == {"workspaceGid": WORKSPACE, "projects": [P2, P1]}


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-091")
async def test_req098_the_lists_are_read_live_and_an_archived_project_is_left_out() -> None:
    base = "https://app.asana.com"
    with respx.mock(base_url=base) as router:
        workspaces = router.get("/api/1.0/workspaces").respond(
            200,
            json={"data": [{"gid": WORKSPACE, "name": "Synthetic Workspace"}, {"gid": "x"}]},
        )
        projects = router.get("/api/1.0/projects").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "data": [
                            {"gid": P1, "name": "Synthetic One", "archived": False},
                            {"gid": P2, "name": "Synthetic Old", "archived": True},
                        ],
                        "next_page": {"offset": "tok"},
                    },
                ),
                httpx.Response(200, json={"data": [{"gid": P3, "name": "Synthetic Three"}]}),
            ]
        )
        async with SourceClient("asana", base, RequestBudget(limit=100, window_seconds=60)) as c:
            connector = AsanaConnector(c)
            assert await connector.list_workspaces() == [(WORKSPACE, "Synthetic Workspace")]
            assert await connector.list_projects(WORKSPACE) == [
                (P1, "Synthetic One"),
                (P3, "Synthetic Three"),
            ]
            with pytest.raises(ValueError, match="workspace"):
                await connector.list_projects("../x")
    assert workspaces.call_count == 1
    first, second = (call.request.url.params for call in projects.calls)
    assert first["workspace"] == WORKSPACE
    assert first["archived"] == "false"
    assert second["offset"] == "tok"
    assert all(call.request.method == "GET" for call in projects.calls)


@pytest.mark.req("REQ-091")
async def test_req091_a_workspace_that_is_not_digits_is_422_and_no_request_leaves() -> None:
    connector = _Lists()
    async with _client(_app(factories={"asana": _lists(connector)})) as client:
        for value in ("abc", "12 3", "", "1/../2"):
            response = await client.get(f"{ASANA}/projects", params={"workspace": value})
            assert response.status_code == 422
        assert (await client.get(f"{ASANA}/projects")).status_code == 422
    assert connector.asked == []


@pytest.mark.req("REQ-002")
async def test_req002_a_user_without_the_admin_role_gets_403_on_each_asana_route() -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.get(f"{ASANA}/workspaces")).status_code == 403
        assert (await client.get(f"{ASANA}/projects?workspace={WORKSPACE}")).status_code == 403
        assert (await client.put(ASANA, json={"enabled": True})).status_code == 403
        assert (
            await client.post(f"{ASANA}/connect", json={"secret": API_TOKEN})
        ).status_code == 403


@pytest.mark.req("REQ-089")
@pytest.mark.parametrize("extra", [{"baseUrl": "https://x.example"}, {"account": "a@b.test"}])
async def test_req089_connect_with_an_address_or_an_account_is_422_with_a_field_message(
    extra: dict[str, str],
) -> None:
    factory = _Factory(OK)
    async with _client(_app(factories={"asana": factory})) as client:
        response = await client.post(f"{ASANA}/connect", json={"secret": API_TOKEN, **extra})
    assert response.status_code == 422
    [error] = response.json()["errors"]
    assert error["field"] == next(iter(extra))
    assert error["message"].startswith("Asana needs")
    assert factory.setups == []


# --- database ---


@pytest.mark.integration
@pytest.mark.req("REQ-089")
@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-002")
async def test_req089_a_pass_stores_the_token_encrypted_and_a_failure_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    fail = _Factory(AccessCheck(False, "access_rejected", None, ()))
    async with _client(_app(app_engine, factories={"asana": fail})) as client:
        refused = await client.post(f"{ASANA}/connect", json={"secret": API_TOKEN})
    assert refused.json()["ok"] is False
    assert API_TOKEN not in refused.text
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
    assert _stored(migrated_url, AUDIT) == []
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"asana": factory})) as client:
        response = await client.post(f"{ASANA}/connect", json={"secret": f" {API_TOKEN}\n"})
    assert response.json()["ok"] is True
    assert API_TOKEN not in response.text
    assert factory.setups[0].credentials == {"secret": API_TOKEN}
    [(blob,)] = _stored(
        migrated_url,
        "SELECT ciphertext FROM app.connector_credential WHERE source = 'asana'",
    )
    assert unseal(parse_key(KEY), A, "asana", bytes(blob)) == {"secret": API_TOKEN}
    assert _stored(migrated_url, AUDIT) == [("connector.access_saved",)]


@pytest.mark.integration
@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-091")
async def test_req098_the_lists_return_id_and_name_and_store_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    connector = _Lists()
    app = _app(app_engine, A, factories={"asana": _lists(connector)})
    async with _client(app) as client:
        assert (await client.get(f"{ASANA}/workspaces")).status_code == 409
        await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
        workspaces = await client.get(f"{ASANA}/workspaces")
        projects = await client.get(f"{ASANA}/projects", params={"workspace": WORKSPACE})
    assert workspaces.json() == [{"id": WORKSPACE, "name": "Synthetic Workspace"}]
    assert projects.json() == [
        {"id": P1, "name": "Synthetic One"},
        {"id": P2, "name": "Synthetic Two"},
    ]
    assert connector.asked == [WORKSPACE]
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'asana'") == []
    assert _stored(migrated_url, "SELECT 1 FROM raw.record WHERE source = 'asana'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_a_rate_limit_is_503_and_a_source_error_is_502_without_its_text(
    app_engine: AsyncEngine,
) -> None:
    await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
    limited = _app(app_engine, A, factories={"asana": _lists(_Lists(RateLimitedError()))})
    async with _client(limited) as client:
        assert (await client.get(f"{ASANA}/workspaces")).status_code == 503
    broken = _app(app_engine, A, factories={"asana": _lists(_Lists(RuntimeError("leak-9f3")))})
    async with _client(broken) as client:
        response = await client.get(f"{ASANA}/projects", params={"workspace": WORKSPACE})
    assert response.status_code == 502
    assert "leak-9f3" not in response.text


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_a_list_never_uses_the_access_of_another_tenant(
    app_engine: AsyncEngine,
) -> None:
    await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
    async with _client(_app(app_engine, B, factories={"asana": _lists(_Lists())})) as client:
        assert (await client.get(f"{ASANA}/workspaces")).status_code == 409


async def _put(app_engine: AsyncEngine, body: dict[str, Any]) -> httpx.Response:
    async with _client(_app(app_engine, A)) as client:
        return await client.put(ASANA, json=body)


@pytest.mark.integration
@pytest.mark.req("REQ-091")
async def test_req091_put_saves_ids_only_and_writes_one_selection_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
    response = await _put(app_engine, {"workspaceGid": WORKSPACE, "projects": [P1, P2]})
    assert response.status_code == 200
    [(config,)] = _stored(migrated_url, CONFIG.format(t=A))
    assert config == {"workspaceGid": WORKSPACE, "projects": [P1, P2]}
    assert _stored(migrated_url, AUDIT) == [("connector.selection_changed",)]
    assert _stored(migrated_url, JOBS) == [({"source": "asana"},)]


@pytest.mark.integration
@pytest.mark.req("REQ-091")
@pytest.mark.parametrize(
    "body",
    [
        {"projects": []},
        {"projects": ["PRJ"]},
        {"workspaceGid": "ws"},
        {"sprintField": "customfield_10020"},
        {"baseUrl": "https://x.example"},
    ],
)
async def test_req091_put_with_a_bad_key_list_or_id_is_422_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str, body: dict[str, Any]
) -> None:
    response = await _put(app_engine, body)
    assert response.status_code == 422
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'asana'") == []
    assert _stored(migrated_url, AUDIT) == []


def _seed_selection(url: str) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, enabled, config)"
                " VALUES (:t, 'asana', true, CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"workspaceGid": WORKSPACE, "projects": [P1, P2]})},
        )
    engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-091")
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize(("confirm", "deselected"), [(True, [P1]), (False, None)])
async def test_req091_a_confirmed_removal_carries_the_deselected_project_ids(
    app_engine: AsyncEngine, migrated_url: str, confirm: bool, deselected: list[str] | None
) -> None:
    _seed_selection(migrated_url)
    await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
    body = {"projects": [P2, P3], "confirmRemoval": confirm}
    assert (await _put(app_engine, body)).status_code == 200
    expected = {"source": "asana", **({"deselectedProjects": deselected} if deselected else {})}
    assert _stored(migrated_url, JOBS) == [(expected,)]
    [(config,)] = _stored(migrated_url, CONFIG.format(t=A))
    assert config == {"workspaceGid": WORKSPACE, "projects": [P2, P3]}


@pytest.mark.integration
@pytest.mark.req("REQ-091")
async def test_req091_a_new_workspace_without_its_projects_is_422_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _seed_selection(migrated_url)
    await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
    response = await _put(app_engine, {"workspaceGid": OTHER_WORKSPACE})
    assert response.status_code == 422
    [(config,)] = _stored(migrated_url, CONFIG.format(t=A))
    assert config == {"workspaceGid": WORKSPACE, "projects": [P1, P2]}
    assert _stored(migrated_url, AUDIT) == []
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-091")
@pytest.mark.parametrize(
    "body",
    [
        {"workspaceGid": OTHER_WORKSPACE, "projects": [P3]},
        {"workspaceGid": WORKSPACE},  # the stored workspace again: the projects stay
    ],
)
async def test_req091_a_workspace_is_saved_with_its_projects_or_when_it_does_not_change(
    app_engine: AsyncEngine, migrated_url: str, body: dict[str, Any]
) -> None:
    _seed_selection(migrated_url)
    assert (await _put(app_engine, body)).status_code == 200
    [(config,)] = _stored(migrated_url, CONFIG.format(t=A))
    assert config == {"workspaceGid": WORKSPACE, "projects": [P1, P2], **body}


@pytest.mark.integration
@pytest.mark.req("REQ-098")
async def test_req098_the_overview_lists_asana_with_its_status_and_filters(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _seed_selection(migrated_url)
    async with _client(_app(app_engine, A)) as client:
        before = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
        await seed_credentials(app_engine, A, "asana", {"secret": API_TOKEN})
        after = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert before["asana"]["status"] == "not_connected"
    assert after["asana"]["status"] == "connected"
    assert after["asana"]["filters"] == {"workspaceGid": WORKSPACE, "projects": [P1, P2]}
    assert after["asana"]["counts"] == {}
