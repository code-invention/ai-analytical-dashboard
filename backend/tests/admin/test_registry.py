# ruff: noqa: F811
"""AIAD registry clients and projects the Admin creates and maintains, synthetic data (REQ-017)."""

import asyncio

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from admin.test_links import (  # noqa: F401
    CLIENT,
    OTHER_CLIENT,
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
from isolation.support import role_url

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


async def test_req017_admin_links_an_unlinked_company_to_a_client_and_adds_a_second(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    _company(migrated_url, "h2", "Northwind Traders AG")
    url = f"{BASE}/clients/{CLIENT}/links"
    async with _client(_app(app_engine)) as client:
        first = await client.post(url, json={"source": "hubspot", "sourceId": "h1"})
        second = await client.post(url, json={"source": "hubspot", "sourceId": "h2"})
        unlinked = (await client.get(f"{BASE}/clients/unlinked-records")).json()
        listed = (await client.get(f"{BASE}/clients")).json()

    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["links"] == [
        {"source": "hubspot", "sourceId": "h1", "name": "Northwind Traders GmbH"}
    ]
    assert second.json() == listed[0]
    assert sorted(link["sourceId"] for link in listed[0]["links"]) == ["h1", "h2"]
    assert unlinked == []
    assert _sql(migrated_url, "SELECT kind FROM app.job WHERE kind = 'link.suggest'") != []


async def test_req017_admin_links_a_jira_project_to_a_project(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "project", PROJECT, "Portal")
    _jira_project(migrated_url, "J-1", "Portal Relaunch")
    async with _client(_app(app_engine)) as client:
        linked = await client.post(
            f"{BASE}/projects/{PROJECT}/links", json={"source": "jira", "sourceId": "J-1"}
        )
        unlinked = (await client.get(f"{BASE}/projects/unlinked-records")).json()

    assert linked.status_code == 201
    assert linked.json() == {
        "id": PROJECT,
        "name": "Portal",
        "clientId": None,
        "links": [{"source": "jira", "sourceId": "J-1", "name": "Portal Relaunch"}],
    }
    assert unlinked == []


async def test_req017_a_link_settles_the_pending_suggestions_of_the_source_record(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _registry(migrated_url, "client", OTHER_CLIENT, "Northwind Traders Group")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    _sql(
        migrated_url,
        "INSERT INTO core.link_suggestion (tenant_id, entity_type, entity_id, source, source_id,"
        " confidence, reason, status) SELECT :t, 'client', c, 'hubspot', 'h1', 0.5, 'r', 'pending'"
        " FROM unnest(CAST(:ids AS uuid[])) c",
        t=A,
        ids=[CLIENT, OTHER_CLIENT],
    )
    async with _client(_app(app_engine)) as client:
        linked = await client.post(
            f"{BASE}/clients/{CLIENT}/links", json={"source": "hubspot", "sourceId": "h1"}
        )
        pending = (await client.get("/api/admin/link-suggestions")).json()

    assert linked.status_code == 201
    assert pending == []
    assert _sql(
        migrated_url,
        "SELECT entity_id::text, status FROM core.link_suggestion ORDER BY status",
    ) == [(CLIENT, "accepted"), (OTHER_CLIENT, "rejected")]


_UNKNOWN = "00000000-0000-0000-0000-0000000000ff"


@pytest.mark.parametrize("kind", ["client", "project"])
async def test_req017_a_link_fails_with_404_409_422_or_403(
    app_engine: AsyncEngine, migrated_url: str, kind: str
) -> None:
    plural = f"{kind}s"
    _registry(migrated_url, kind, CLIENT, "Northwind Traders")
    _registry(migrated_url, kind, OTHER_CLIENT, "Other")
    if kind == "client":
        _company(migrated_url, "h1", "Northwind Traders GmbH")
        source, jira_id = "hubspot", _jira_client(migrated_url, "JC", "Jira Client")
    else:
        _moco_project(migrated_url, "h1", "Northwind Relaunch")
        _jira_project(migrated_url, "JP", "Jira Project")
        source = "moco"
        jira_id = _sql(migrated_url, "SELECT id::text FROM core.project WHERE source = 'jira'")[0][
            0
        ]
    ok = {"source": source, "sourceId": "h1"}
    async with _client(_app(app_engine)) as client:
        results = [
            await client.post(f"{BASE}/{plural}/{CLIENT}/links", json=ok),
            await client.post(f"{BASE}/{plural}/{OTHER_CLIENT}/links", json=ok),  # linked already
            await client.post(f"{BASE}/{plural}/{_UNKNOWN}/links", json=ok),  # unknown record
            await client.post(f"{BASE}/{plural}/{jira_id}/links", json=ok),  # not a registry one
            await client.post(
                f"{BASE}/{plural}/{CLIENT}/links", json={"source": source, "sourceId": "nope"}
            ),
            await client.post(
                f"{BASE}/{plural}/{CLIENT}/links", json={"source": "aiad", "sourceId": OTHER_CLIENT}
            ),
            await client.post(f"{BASE}/{plural}/{CLIENT}/links", json={**ok, "extra": 1}),
            await client.post(f"{BASE}/{plural}/{CLIENT}/links", json={"source": source}),
            await client.post(
                f"{BASE}/{plural}/{CLIENT}/links", json={"source": source, "sourceId": "x" * 201}
            ),
        ]
    async with _client(_app(app_engine, roles=("management",))) as client:
        denied = await client.post(f"{BASE}/{plural}/{CLIENT}/links", json=ok)

    assert [r.status_code for r in results] == [201, 409, 404, 404, 404, 404, 422, 422, 422]
    assert results[4].json()["title"] == "Source record not found"
    assert results[5].json()["title"] == "Source record not found"
    assert denied.status_code == 403
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(1,)]


async def test_req017_two_concurrent_links_of_one_record_leave_one_link(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _registry(migrated_url, "client", OTHER_CLIENT, "Other")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    second = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    body = {"source": "hubspot", "sourceId": "h1"}
    try:
        async with _client(_app(app_engine)) as one, _client(_app(second)) as two:
            codes = [
                r.status_code
                for r in await asyncio.gather(
                    one.post(f"{BASE}/clients/{CLIENT}/links", json=body),
                    two.post(f"{BASE}/clients/{OTHER_CLIENT}/links", json=body),
                )
            ]
    finally:
        await second.dispose()

    assert sorted(codes) == [201, 409]
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(1,)]


def _app_conn(migrated_url: str) -> Connection:
    engine = create_engine(role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    conn = engine.connect()
    conn.execute(text("SELECT set_config('app.tenant_id', :t, false)"), {"t": A})
    conn.execute(text("SELECT set_config('app.roles', 'admin', false)"))
    conn.execute(text("SET lock_timeout = '300ms'"))
    conn.commit()
    return conn


_LINK_SQL = text(
    "SELECT core.admin_link_registry_record('client', CAST(:i AS uuid), 'hubspot', 'h1')"
)


def test_req017_the_database_lock_makes_a_second_link_of_one_record_wait_then_return_minus_2(
    migrated_url: str, clean_rows: None
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _registry(migrated_url, "client", OTHER_CLIENT, "Other")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    first, second = _app_conn(migrated_url), _app_conn(migrated_url)
    try:
        assert first.execute(_LINK_SQL, {"i": CLIENT}).scalar_one() == 0
        with pytest.raises(OperationalError, match="lock timeout"):
            second.execute(_LINK_SQL, {"i": OTHER_CLIENT})
        second.rollback()
        second.execute(text("SET lock_timeout = 0"))
        first.commit()
        assert second.execute(_LINK_SQL, {"i": OTHER_CLIENT}).scalar_one() == -2
    finally:
        first.close()
        second.close()


def test_req017_a_delete_that_starts_while_a_link_is_in_flight_waits_for_its_commit(
    migrated_url: str, clean_rows: None
) -> None:
    _registry(migrated_url, "client", CLIENT, "Northwind Traders")
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    # A delete already past its source_ref delete can still leave an orphan row (AIAD-417).
    link, delete = _app_conn(migrated_url), _app_conn(migrated_url)
    try:
        assert link.execute(_LINK_SQL, {"i": CLIENT}).scalar_one() == 0
        with pytest.raises(OperationalError, match="lock timeout"):
            delete.execute(
                text("SELECT core.admin_delete_registry_record('client', CAST(:i AS uuid))"),
                {"i": CLIENT},
            )
        delete.rollback()
        delete.execute(text("SET lock_timeout = 0"))
        link.commit()
        assert (
            delete.execute(
                text("SELECT core.admin_delete_registry_record('client', CAST(:i AS uuid))"),
                {"i": CLIENT},
            ).scalar_one()
            == 0
        )
        delete.commit()
    finally:
        link.close()
        delete.close()
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(0,)]
