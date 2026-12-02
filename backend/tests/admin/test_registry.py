# ruff: noqa: F811
"""AIAD registry clients and projects the Admin creates and maintains, synthetic data (REQ-017)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_links import (  # noqa: F401
    CLIENT,
    PROJECT,
    A,
    B,
    FakeModel,
    _app,
    _client,
    _company,
    _moco_project,
    _registry,
    _sql,
    _suggest,
    app_engine,
    clean_rows,
    worker,
)
from db.conftest import migrated_url  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-017")]

BASE = "/api/admin/registry"


def _jira_project(url: str, source_id: str, name: str, tenant: str = A) -> None:
    _sql(
        url,
        "INSERT INTO core.project (tenant_id, source, source_id, name) VALUES (:t, 'jira', :s, :n)",
        t=tenant,
        s=source_id,
        n=name,
    )


def _jira_client(url: str, source_id: str, name: str) -> str:
    return str(
        _sql(
            url,
            "INSERT INTO core.client (tenant_id, source, source_id, name)"
            " VALUES (:t, 'jira', :s, :n) RETURNING id::text",
            t=A,
            s=source_id,
            n=name,
        )[0][0]
    )


async def test_req017_admin_creates_a_client_by_name_and_lists_it(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        created = await client.post(f"{BASE}/clients", json={"name": "  Northwind Traders "})
        listed = (await client.get(f"{BASE}/clients")).json()

    assert created.status_code == 201
    assert created.json()["name"] == "Northwind Traders"
    assert listed == [{"id": created.json()["id"], "name": "Northwind Traders", "links": []}]
    assert _sql(migrated_url, "SELECT source, name FROM core.client") == [
        ("aiad", "Northwind Traders")
    ]
    assert _sql(migrated_url, "SELECT kind FROM app.job WHERE kind = 'link.suggest'") != []


async def test_req017_a_project_from_a_jira_record_takes_its_name_and_link(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _jira_project(migrated_url, "J-1", "Portal Relaunch")
    async with _client(_app(app_engine)) as client:
        unlinked = (await client.get(f"{BASE}/projects/unlinked-records")).json()
        created = await client.post(f"{BASE}/projects", json={"source": "jira", "sourceId": "J-1"})
        after = (await client.get(f"{BASE}/projects/unlinked-records")).json()
        listed = (await client.get(f"{BASE}/projects")).json()

    assert unlinked == [{"source": "jira", "sourceId": "J-1", "name": "Portal Relaunch"}]
    assert created.status_code == 201
    assert after == []
    link = {"source": "jira", "sourceId": "J-1", "name": "Portal Relaunch"}
    assert listed == [
        {"id": created.json()["id"], "name": "Portal Relaunch", "clientId": None, "links": [link]}
    ]
    assert _sql(migrated_url, "SELECT source, source_id, entity_type FROM core.source_ref") == [
        ("jira", "J-1", "project")
    ]


async def test_req017_a_project_from_a_moco_record_names_the_aiad_client(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _moco_project(migrated_url, "m1", "Time Entry Project")
    async with _client(_app(app_engine)) as client:
        aiad_client = (await client.post(f"{BASE}/clients", json={"name": "Northwind"})).json()
        created = await client.post(
            f"{BASE}/projects",
            json={"source": "moco", "sourceId": "m1", "clientId": aiad_client["id"]},
        )
        listed = (await client.get(f"{BASE}/projects")).json()

    assert created.status_code == 201
    assert listed[0]["clientId"] == aiad_client["id"]
    assert listed[0]["links"][0]["source"] == "moco"


async def test_req017_a_hubspot_company_becomes_a_client_link(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    async with _client(_app(app_engine)) as client:
        created = await client.post(f"{BASE}/clients", json={"source": "hubspot", "sourceId": "h1"})
    assert created.status_code == 201
    assert created.json()["links"][0]["name"] == "Northwind Traders GmbH"


async def test_req017_a_linked_or_missing_source_record_writes_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _jira_project(migrated_url, "J-1", "Portal Relaunch")
    body = {"source": "jira", "sourceId": "J-1"}
    async with _client(_app(app_engine)) as client:
        first = await client.post(f"{BASE}/projects", json=body)
        again = await client.post(f"{BASE}/projects", json=body)
        missing = await client.post(f"{BASE}/projects", json={"source": "jira", "sourceId": "x"})

    assert (first.status_code, again.status_code, missing.status_code) == (201, 409, 404)
    assert _sql(migrated_url, "SELECT count(*) FROM core.project WHERE source = 'aiad'") == [(1,)]
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(1,)]


async def test_req017_names_are_validated_and_unique_ignoring_case(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine)) as client:
        first = await client.post(f"{BASE}/clients", json={"name": "Northwind"})
        same = await client.post(f"{BASE}/clients", json={"name": "NORTHWIND"})
        other_type = await client.post(f"{BASE}/projects", json={"name": "Northwind"})
        blank = await client.post(f"{BASE}/clients", json={"name": "   "})
        long = await client.post(f"{BASE}/clients", json={"name": "x" * 201})
        both = await client.post(
            f"{BASE}/clients", json={"name": "A", "source": "jira", "sourceId": "1"}
        )
        neither = await client.post(f"{BASE}/clients", json={})
        client_of_client = await client.post(
            f"{BASE}/clients", json={"name": "B", "clientId": CLIENT}
        )
        bad_type = await client.get(f"{BASE}/people")

    codes = [r.status_code for r in (first, same, other_type, blank, long, both, neither)]
    assert codes == [201, 409, 201, 422, 422, 422, 422]
    assert client_of_client.status_code == 422
    assert bad_type.status_code == 422


async def test_req017_a_project_client_must_be_an_aiad_client_of_the_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    jira_client = _jira_client(migrated_url, "JC", "Jira Client")
    async with _client(_app(app_engine)) as client:
        project = await client.post(f"{BASE}/projects", json={"name": "P"})
        jira = await client.post(f"{BASE}/projects", json={"name": "Q", "clientId": jira_client})
        missing = await client.post(f"{BASE}/projects", json={"name": "R", "clientId": CLIENT})
        patched = await client.patch(
            f"{BASE}/projects/{project.json()['id']}", json={"clientId": jira_client}
        )

    assert (jira.status_code, missing.status_code, patched.status_code) == (422, 422, 422)


async def test_req017_rename_shows_in_the_list_and_in_link_suggestions(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    async with _client(_app(app_engine)) as client:
        created = (await client.post(f"{BASE}/clients", json={"name": "Old Name"})).json()
        assert await _suggest(worker, FakeModel()) == 0
        renamed = await client.patch(
            f"{BASE}/clients/{created['id']}", json={"name": "Northwind Traders"}
        )
        listed = (await client.get(f"{BASE}/clients")).json()
        assert await _suggest(worker, FakeModel()) == 1
        suggestions = (await client.get("/api/admin/link-suggestions")).json()

    assert renamed.status_code == 204
    assert listed[0]["name"] == "Northwind Traders"
    assert suggestions[0]["aiadRecord"]["name"] == "Northwind Traders"


async def test_req017_a_project_client_can_be_set_and_cleared(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine)) as client:
        aiad_client = (await client.post(f"{BASE}/clients", json={"name": "C"})).json()
        project = (await client.post(f"{BASE}/projects", json={"name": "P"})).json()
        url = f"{BASE}/projects/{project['id']}"
        await client.patch(url, json={"clientId": aiad_client["id"]})
        set_to = (await client.get(f"{BASE}/projects")).json()[0]["clientId"]
        await client.patch(url, json={"name": "P2"})
        kept = (await client.get(f"{BASE}/projects")).json()[0]["clientId"]
        await client.patch(url, json={"clientId": None})
        cleared = (await client.get(f"{BASE}/projects")).json()[0]["clientId"]
        taken = await client.post(f"{BASE}/projects", json={"name": "Other"})
        clash = await client.patch(f"{BASE}/projects/{taken.json()['id']}", json={"name": "p2"})
        empty = await client.patch(url, json={})

    assert (set_to, kept, cleared) == (aiad_client["id"], aiad_client["id"], None)
    assert (clash.status_code, empty.status_code) == (409, 422)


async def test_req017_delete_removes_links_and_suggestions_and_unlinks_projects(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    _company(migrated_url, "h2", "Northwind Traders AG")
    async with _client(_app(app_engine)) as client:
        created = (
            await client.post(f"{BASE}/clients", json={"source": "hubspot", "sourceId": "h1"})
        ).json()
        project = (
            await client.post(f"{BASE}/projects", json={"name": "P", "clientId": created["id"]})
        ).json()
        assert await _suggest(worker, FakeModel()) == 1  # h2 against the new client
        deleted = await client.delete(f"{BASE}/clients/{created['id']}")
        unlinked = (await client.get(f"{BASE}/clients/unlinked-records")).json()
        projects = (await client.get(f"{BASE}/projects")).json()

    assert deleted.status_code == 204
    assert sorted(u["sourceId"] for u in unlinked) == ["h1", "h2"]
    assert projects[0]["id"] == project["id"] and projects[0]["clientId"] is None
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(0,)]
    assert _sql(migrated_url, "SELECT count(*) FROM core.link_suggestion") == [(0,)]
    assert _sql(migrated_url, "SELECT count(*) FROM core.client") == [(0,)]


async def test_req017_a_source_record_cannot_be_renamed_or_deleted(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    jira_client = _jira_client(migrated_url, "JC", "Jira Client")
    _jira_project(migrated_url, "J-1", "Jira Project")
    jira_project = _sql(migrated_url, "SELECT id::text FROM core.project")[0][0]
    async with _client(_app(app_engine)) as client:
        results = [
            await client.patch(f"{BASE}/clients/{jira_client}", json={"name": "X"}),
            await client.delete(f"{BASE}/clients/{jira_client}"),
            await client.patch(f"{BASE}/projects/{jira_project}", json={"name": "X"}),
            await client.delete(f"{BASE}/projects/{jira_project}"),
            await client.delete(f"{BASE}/clients/{jira_project}"),  # right id, wrong type
        ]

    assert [r.status_code for r in results] == [404] * 5
    assert _sql(migrated_url, "SELECT name FROM core.client") == [("Jira Client",)]
    assert _sql(migrated_url, "SELECT name FROM core.project") == [("Jira Project",)]


async def test_req017_a_new_record_gets_a_suggestion_when_the_job_runs(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    async with _client(_app(app_engine)) as client:
        await client.post(f"{BASE}/clients", json={"name": "Northwind Traders"})
        suggested = await _suggest(worker, FakeModel())

    assert suggested == 1
    assert _sql(migrated_url, "SELECT source_id, status FROM core.link_suggestion") == [
        ("h1", "pending")
    ]


async def test_req017_only_an_admin_reaches_the_registry_and_only_in_its_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders", B)
    _registry(migrated_url, "project", PROJECT, "Portal", B)
    async with _client(_app(app_engine, roles=("management",))) as client:
        denied = [
            await client.get(f"{BASE}/clients"),
            await client.get(f"{BASE}/projects/unlinked-records"),
            await client.post(f"{BASE}/clients", json={"name": "X"}),
            await client.patch(f"{BASE}/clients/{CLIENT}", json={"name": "X"}),
            await client.delete(f"{BASE}/clients/{CLIENT}"),
        ]
    async with _client(_app(app_engine, A)) as client:
        other = [
            await client.patch(f"{BASE}/clients/{CLIENT}", json={"name": "X"}),
            await client.delete(f"{BASE}/projects/{PROJECT}"),
        ]
        listed = (await client.get(f"{BASE}/clients")).json()

    assert [r.status_code for r in denied] == [403] * 5
    assert [r.status_code for r in other] == [404, 404]
    assert listed == []
    assert _sql(migrated_url, "SELECT name FROM core.client WHERE tenant_id = :t", t=B) == [
        ("Northwind Traders",)
    ]


async def test_req017_a_rejected_suggestion_survives_create_from_source_and_delete(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    assert await _suggest(worker, FakeModel()) == 1
    suggestion = _sql(migrated_url, "SELECT id::text FROM core.link_suggestion")[0][0]
    async with _client(_app(app_engine)) as client:
        await client.post(f"/api/admin/link-suggestions/{suggestion}/reject")
        created = (
            await client.post(f"{BASE}/clients", json={"source": "hubspot", "sourceId": "h1"})
        ).json()
        await client.delete(f"{BASE}/clients/{created['id']}")

    assert _sql(migrated_url, "SELECT status FROM core.link_suggestion") == [("rejected",)]
    assert await _suggest(worker, FakeModel()) == 0  # the rejected pair is not suggested again


async def test_req017_patch_rejects_a_null_name(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine)) as client:
        created = (await client.post(f"{BASE}/clients", json={"name": "C"})).json()
        null_name = await client.patch(f"{BASE}/clients/{created['id']}", json={"name": None})

    assert null_name.status_code == 422


async def test_req017_create_response_returns_the_full_source_name(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    long_name = "N" * 250
    _jira_project(migrated_url, "J-9", long_name)
    async with _client(_app(app_engine)) as client:
        created = await client.post(f"{BASE}/projects", json={"source": "jira", "sourceId": "J-9"})
        listed = (await client.get(f"{BASE}/projects")).json()

    assert created.json()["links"][0]["name"] == long_name
    assert created.json()["links"] == listed[0]["links"]
    assert created.json()["name"] == "N" * 200
