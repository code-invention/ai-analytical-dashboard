"""The onboarding checklist and its guard on every credential and enable path (AIAD-211, REQ-085).

Tenant B (ew-tec) is still onboarding; tenant A (code-invention) is live. All data is synthetic.
"""

import json
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials, seed_moco
from admin.test_credentials import API_TOKEN, OK, A, B, _app, _client, _Factory, _stored
from admin.test_notion_oauth import _settings
from aiad.auth.session import SessionInfo
from aiad.main import create_app

URL = "/api/admin/onboarding-checklist"
MOCO = "/api/admin/connectors/moco"
CONNECT = {"baseUrl": "acme.mocoapp.com", "secret": API_TOKEN}
FULL = {
    "contactName": "Synthetic Contact",
    "contactEmail": "contact@example.test",
    "plannedSources": ["moco", "teamos"],
    "excludedPagesReviewed": True,
}
AUDIT = (
    "SELECT tool_name, input_summary FROM app.audit_event WHERE tool_name = 'onboarding.completed'"
)
CREDENTIALS = "SELECT tenant_id FROM app.connector_credential"


def _owner(migrated_url: str, sql: str) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text(sql))
    engine.dispose()


def _map_groups(migrated_url: str) -> None:
    _owner(
        migrated_url,
        "INSERT INTO app.tenant_group_map VALUES"
        " ('ew-tec', 'synthetic-g1', 'admin'), ('ew-tec', 'synthetic-g2', 'management')",
    )


def _factories() -> dict[str, Any]:
    return {"moco": _Factory(OK)}


def _items(body: dict[str, Any], kind: str) -> dict[str, str]:
    return {i["key"]: i["state"] for i in body["items"] if i["kind"] == kind}


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_a_new_tenant_has_four_open_config_items_and_four_open_data_steps(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, B)) as client:
        body = (await client.get(URL)).json()
    assert body["status"] == "onboarding"
    assert body["complete"] is False
    assert _items(body, "config") == dict.fromkeys(
        ("contact", "sources", "entraGroups", "excludedPages"), "open"
    )
    assert _items(body, "data") == dict.fromkeys(
        ("connectSources", "firstImport", "reviewClients", "standardDashboards"), "open"
    )
    assert {i["href"] for i in body["items"] if i["kind"] == "data"} == {"/admin/data-sources"}


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_connected_sources_without_an_import_make_only_the_first_step_done(
    app_engine: AsyncEngine,
) -> None:
    await seed_moco(app_engine, A)
    async with _client(_app(app_engine, A)) as client:
        body = (await client.get(URL)).json()
    data = _items(body, "data")
    assert data["connectSources"] == "done"
    assert data["firstImport"] == "open"
    assert data["reviewClients"] == "open"


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_open_data_steps_never_block_and_a_live_tenant_connects(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A, factories=_factories())) as client:
        assert (await client.get(URL)).json()["items"]
        response = await client.post(f"{MOCO}/connect", json=CONNECT)
    assert response.status_code == 200
    assert _stored(migrated_url, CREDENTIALS) == [(A,)]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_connect_answers_409_with_the_open_items_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, B, factories={"moco": factory})) as client:
        response = await client.post(f"{MOCO}/connect", json=CONNECT)
    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["openItems"] == ["contact", "sources", "entraGroups", "excludedPages"]
    assert "Synthetic" not in response.text
    assert factory.setups == []  # no network test for a blocked tenant
    assert _stored(migrated_url, CREDENTIALS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_enabling_a_connector_answers_409_but_filters_and_disabling_do_not(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, B)) as client:
        blocked = await client.put(f"{MOCO}", json={"enabled": True})
        disabled = await client.put(f"{MOCO}", json={"enabled": False})
    assert blocked.status_code == 409
    assert blocked.json()["openItems"]
    assert disabled.status_code == 200
    assert _stored(
        migrated_url, "SELECT enabled FROM app.connector WHERE tenant_id = 'ew-tec'"
    ) == [(False,)]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_resume_answers_409_but_pause_and_remove_stay_open(
    app_engine: AsyncEngine,
) -> None:
    await seed_credentials(app_engine, B, "moco", {"secret": API_TOKEN}, "https://acme.mocoapp.com")
    async with _client(_app(app_engine, B)) as client:
        paused = await client.post(f"{MOCO}/pause")
        resumed = await client.post(f"{MOCO}/resume")
        removed = await client.delete(f"{MOCO}/credentials")
        listed = await client.get("/api/admin/connectors")
    assert paused.status_code == 204
    assert resumed.status_code == 409
    assert removed.status_code == 204
    assert listed.status_code == 200


def _oauth_app(engine: AsyncEngine, tenant: str) -> Any:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", ("admin",))

    return create_app(_settings(), engine=engine, session_lookup=lookup)


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_the_notion_oauth_start_answers_409(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_oauth_app(app_engine, B)) as client:
        response = await client.get("/api/admin/connectors/teamos/oauth/start")
    assert response.status_code == 409
    assert response.json()["openItems"]
    assert _stored(migrated_url, CREDENTIALS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-051")
async def test_req085_the_last_item_completes_the_checklist_sets_live_and_writes_one_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _map_groups(migrated_url)
    async with _client(_app(app_engine, B, factories=_factories())) as client:
        first = await client.put(URL, json={**FULL, "excludedPagesReviewed": False})
        assert first.json()["complete"] is False
        assert _items(first.json(), "config")["excludedPages"] == "open"
        assert (await client.post(f"{MOCO}/connect", json=CONNECT)).status_code == 409
        done = await client.put(URL, json={"excludedPagesReviewed": True})
        assert done.status_code == 200
        assert done.json()["status"] == "live"
        assert set(_items(done.json(), "config").values()) == {"done"}
        assert (await client.post(f"{MOCO}/connect", json=CONNECT)).status_code == 200
    rows = _stored(migrated_url, AUDIT)
    assert rows == [("onboarding.completed", "source=onboarding")]
    assert "contact" not in rows[0][1]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_without_mapped_groups_the_checklist_stays_open(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, B)) as client:
        body = (await client.put(URL, json=FULL)).json()
    assert body["status"] == "onboarding"
    assert _items(body, "config")["entraGroups"] == "open"
    assert _stored(migrated_url, AUDIT) == []


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-051")
async def test_req085_groups_mapped_last_then_a_save_without_values_sets_live_with_one_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    """The "Finish setup" button of the Onboarding page sends this save (`PUT {}`)."""
    async with _client(_app(app_engine, B, factories=_factories())) as client:
        assert (await client.put(URL, json=FULL)).json()["status"] == "onboarding"
        _map_groups(migrated_url)
        # The groups alone change nothing: every item is done, and the tenant is still onboarding.
        waiting = (await client.get(URL)).json()
        assert waiting["complete"] is True
        assert waiting["status"] == "onboarding"
        assert (await client.post(f"{MOCO}/connect", json=CONNECT)).status_code == 409
        done = await client.put(URL, json={})
        assert done.status_code == 200
        assert done.json()["status"] == "live"
        assert set(_items(done.json(), "config").values()) == {"done"}
        assert done.json()["contactName"] == FULL["contactName"]
        assert done.json()["plannedSources"] == FULL["plannedSources"]
        # A second save without values keeps the tenant live and writes no second audit row.
        assert (await client.put(URL, json={})).json()["status"] == "live"
        assert (await client.post(f"{MOCO}/connect", json=CONNECT)).status_code == 200
    assert _stored(migrated_url, AUDIT) == [("onboarding.completed", "source=onboarding")]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_a_completed_checklist_does_not_reopen_and_a_live_tenant_keeps_connecting(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _map_groups(migrated_url)
    async with _client(_app(app_engine, B, factories=_factories())) as client:
        await client.put(URL, json=FULL)
        refused = await client.put(URL, json={"contactName": ""})
        changed = await client.put(URL, json={"contactEmail": "new@example.test"})
        connect = await client.post(f"{MOCO}/connect", json=CONNECT)
    assert refused.status_code == 422
    assert changed.json()["contactEmail"] == "new@example.test"
    assert connect.status_code == 200
    assert _stored(migrated_url, "SELECT status FROM app.tenant WHERE tenant_id = 'ew-tec'") == [
        ("live",)
    ]
    assert len(_stored(migrated_url, AUDIT)) == 1  # one completion only


def _backfill_like(migrated_url: str) -> None:
    """The state migration 0056 leaves: live, a completed row, every item open."""
    _owner(migrated_url, "UPDATE app.tenant SET status = 'live' WHERE tenant_id = 'ew-tec'")
    _owner(
        migrated_url,
        "INSERT INTO app.onboarding_checklist (tenant_id, completed_at) VALUES ('ew-tec', now())",
    )


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_a_backfilled_tenant_saves_one_field_at_a_time_and_never_clears_a_done_item(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _backfill_like(migrated_url)
    async with _client(_app(app_engine, B)) as client:
        before = (await client.get(URL)).json()
        assert before["status"] == "live"
        assert before["complete"] is False  # live, but its items are open
        assert set(_items(before, "config").values()) == {"open"}
        partial = await client.put(URL, json={"contactName": "Synthetic Contact"})
        assert partial.status_code == 200
        assert (await client.put(URL, json={"excludedPagesReviewed": False})).status_code == 200
        await client.put(URL, json={"excludedPagesReviewed": True})
        refused = await client.put(URL, json={"excludedPagesReviewed": False})
        kept = (await client.get(URL)).json()
    assert refused.status_code == 422
    assert kept["status"] == "live"
    assert kept["excludedPagesReviewed"] is True
    assert kept["contactName"] == "Synthetic Contact"
    assert _stored(migrated_url, AUDIT) == []  # completion was not this save


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_no_completion_audit_row_when_the_tenant_is_already_live(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _map_groups(migrated_url)
    _owner(migrated_url, "UPDATE app.tenant SET status = 'live' WHERE tenant_id = 'ew-tec'")
    async with _client(_app(app_engine, B)) as client:
        done = await client.put(URL, json=FULL)
    assert done.status_code == 200
    assert done.json()["complete"] is True
    assert _stored(migrated_url, AUDIT) == []  # complete_onboarding() changed nothing


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_a_finished_sync_run_makes_the_import_and_client_steps_done(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _owner(
        migrated_url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type, ended_at, status)"
        " VALUES ('ew-tec', 'moco', 'backfill', now(), 'success')",
    )
    async with _client(_app(app_engine, B)) as client:
        data = _items((await client.get(URL)).json(), "data")
    assert data["firstImport"] == "done"
    assert data["reviewClients"] == "done"  # nothing is unlinked
    assert data["standardDashboards"] == "open"


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_an_unlinked_record_keeps_the_client_review_open_after_a_run(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _owner(
        migrated_url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type, ended_at, status)"
        " VALUES ('ew-tec', 'moco', 'backfill', now(), 'success')",
    )
    async with _client(_app(app_engine, B)) as client:
        before = _items((await client.get(URL)).json(), "data")
    assert before["reviewClients"] == "done"
    _owner(
        migrated_url,
        "INSERT INTO core.client (tenant_id, source, source_id, name)"
        " VALUES ('ew-tec', 'notion', 't-1', 'Synthetic Co')",
    )
    async with _client(_app(app_engine, B)) as client:
        after = _items((await client.get(URL)).json(), "data")
    assert after["firstImport"] == "done"
    assert after["reviewClients"] == "open"


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.parametrize(
    "body",
    [
        {"contactEmail": "no-at-sign"},
        {"contactEmail": "a b@example.test"},
        {"contactEmail": "x" * 250 + "@example.test"},
        {"contactName": "x" * 201},
        {"plannedSources": ["moco"] * 7},
        {"plannedSources": ["unknown"]},
        {"plannedSources": "moco"},
        {"excludedPagesReviewed": "maybe"},
        {"status": "live"},
    ],
)
async def test_req085_the_put_validates_its_input(
    app_engine: AsyncEngine, body: dict[str, Any]
) -> None:
    async with _client(_app(app_engine, B)) as client:
        response = await client.put(URL, json=body)
    assert response.status_code == 422
    async with _client(_app(app_engine, B)) as client:
        assert (await client.get(URL)).json()["status"] == "onboarding"


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-066")
async def test_req066_only_an_admin_reads_or_writes_and_each_tenant_sees_its_own_row(
    app_engine: AsyncEngine,
) -> None:
    for roles in (("management",), ()):
        async with _client(_app(app_engine, B, roles=roles)) as client:
            assert (await client.get(URL)).status_code == 403
            assert (await client.put(URL, json=FULL)).status_code == 403
    async with _client(_app(app_engine, B)) as client:
        await client.put(URL, json={"contactName": "Synthetic Contact"})
    async with _client(_app(app_engine, A)) as client:
        other = (await client.get(URL)).json()
    assert other["contactName"] == ""
    assert "Synthetic" not in json.dumps(other)


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_the_put_needs_the_csrf_header(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine, B)) as client:
        response = await client.put(URL, json=FULL, headers={"Origin": "http://evil.test"})
    assert response.status_code == 403
