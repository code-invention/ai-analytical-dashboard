from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import API_TOKEN, A, B, _app, _client, _stored
from aiad.sync.contract import Connector
from aiad.sync.factories import ConnectorSetup
from sync.fake import FakeConnector

MOCO = "/api/admin/connectors/moco"
JIRA = "/api/admin/connectors/jira"
JOBS = "SELECT tenant_id, lane, kind, dedupe_key FROM app.job WHERE kind = 'sync.reconcile'"
CONFIG = "SELECT enabled, config FROM app.connector WHERE tenant_id = '{t}' AND source = '{s}'"
JIRA_BODY = {
    "baseUrl": "https://acme.atlassian.net",
    "secret": API_TOKEN,
    "account": "svc@example.test",
}


class _Projects(FakeConnector):
    async def list_projects(self) -> list[tuple[str, str]]:
        return [("AIA", "Synthetic A"), ("TAL", "Excluded"), ("BEE", "Synthetic B")]


@asynccontextmanager
async def _jira_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    yield _Projects("jira")


def _stored_config(url: str, tenant: str, source: str) -> tuple[bool, dict[str, object]]:
    [(enabled, config)] = _stored(url, CONFIG.format(t=tenant, s=source))
    return enabled, config


def _seed_areas(url: str, tenant: str) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config) "
                'VALUES (:t, \'moco\', \'{"areas": ["x"], "baseUrl": "https://a.mocoapp.com"}\')'
            ),
            {"t": tenant},
        )
    engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_tal_in_a_save_request_returns_422_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        for projects in (["AIA", "TAL"], ["tal"]):
            response = await client.put(JIRA, json={"projects": projects})
            assert response.status_code == 422
    assert _stored(migrated_url, CONFIG.format(t=A, s="jira")) == []
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_keys_of_another_source_and_bad_values_return_422(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(JIRA, json={"clientsDatabaseId": "x"})).status_code == 422
        assert (await client.put(JIRA, json={"projects": ["not a key"]})).status_code == 422
        assert (await client.put(JIRA, json={"projects": None})).status_code == 422
        assert (
            await client.put(JIRA, json={"baseUrl": "https://x.atlassian.net"})
        ).status_code == 422
        assert (await client.put("/api/admin/connectors/nope", json={})).status_code == 404


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_changed_filters_are_stored_and_queue_one_reconcile(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        first = await client.put(JIRA, json={"enabled": True, "projects": ["AIA", "BEE", "AIA"]})
        same = await client.put(JIRA, json={"projects": ["AIA", "BEE"]})
        narrowed = await client.put(JIRA, json={"projects": ["AIA"]})
    assert first.json() == {"reconcileQueued": True}
    assert same.json() == {"reconcileQueued": False}
    assert narrowed.json() == {"reconcileQueued": False}  # the first job is still open
    assert _stored_config(migrated_url, A, "jira") == (True, {"projects": ["AIA"]})
    assert _stored(migrated_url, JOBS) == [(A, "high", "sync.reconcile", "reconcile:jira")]


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_saving_only_the_enable_flag_keeps_the_filters_and_queues_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(JIRA, json={"projects": ["AIA"], "sprintField": "customfield_10099"})
        await client.put(JIRA, json={"enabled": True})
        response = await client.put(JIRA, json={"enabled": False})
    assert response.json() == {"reconcileQueued": False}
    assert _stored_config(migrated_url, A, "jira") == (
        False,
        {"projects": ["AIA"], "sprintField": "customfield_10099"},
    )


@pytest.mark.integration
@pytest.mark.req("REQ-010")
@pytest.mark.req("REQ-086")
async def test_req086_moco_update_with_areas_returns_422_and_without_it_keeps_the_stored_value(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _seed_areas(migrated_url, A)
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(MOCO, json={"areas": ["y"]})).status_code == 422
        assert (await client.put(MOCO, json={"areas": []})).status_code == 422
        assert (await client.put(MOCO, json={"enabled": True})).status_code == 200
    enabled, config = _stored_config(migrated_url, A, "moco")
    assert enabled is True
    assert config == {"areas": ["x"], "baseUrl": "https://a.mocoapp.com"}
    assert _stored(migrated_url, JOBS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_jira_save_keeps_the_base_url_and_teamos_keys_save_under_notion(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(f"{JIRA}/credentials", json=JIRA_BODY)).status_code == 204
        await client.put(JIRA, json={"projects": ["AIA"]})
        teamos = await client.put(
            "/api/admin/connectors/teamos",
            json={"projectsDatabaseId": "a" * 32, "clientsDatabaseId": "b" * 32},
        )
    assert teamos.status_code == 200
    assert _stored_config(migrated_url, A, "jira")[1] == {
        "baseUrl": "https://acme.atlassian.net",
        "projects": ["AIA"],
    }
    assert _stored_config(migrated_url, A, "notion")[1] == {
        "projectsDatabaseId": "a" * 32,
        "clientsDatabaseId": "b" * 32,
    }


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_a_tenant_saves_only_its_own_config(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(JIRA, json={"projects": ["AIA"]})
    async with _client(_app(app_engine, B)) as client:
        await client.put(JIRA, json={"projects": ["BEE"]})
    assert _stored_config(migrated_url, A, "jira")[1] == {"projects": ["AIA"]}
    assert _stored_config(migrated_url, B, "jira")[1] == {"projects": ["BEE"]}


@pytest.mark.req("REQ-010")
async def test_req010_only_an_admin_saves_a_config() -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.put(JIRA, json={"enabled": True})).status_code == 403
        assert (await client.get(f"{JIRA}/projects")).status_code == 403


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_project_list_marks_tal_not_selectable_and_shows_the_selection(
    app_engine: AsyncEngine,
) -> None:
    app = _app(app_engine, A, factories={"jira": _jira_factory})
    async with _client(app) as client:
        assert (await client.get(f"{JIRA}/projects")).status_code == 409
        await client.put(f"{JIRA}/credentials", json=JIRA_BODY)
        await client.put(JIRA, json={"projects": ["BEE"]})
        response = await client.get(f"{JIRA}/projects")
    assert response.status_code == 200
    assert response.json() == [
        {"key": "AIA", "name": "Synthetic A", "selected": False, "selectable": True},
        {"key": "TAL", "name": "Excluded", "selected": False, "selectable": False},
        {"key": "BEE", "name": "Synthetic B", "selected": True, "selectable": True},
    ]
