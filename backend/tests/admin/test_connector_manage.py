"""Manage API: pause, resume and remove access, each with one audit row (AIAD-381, REQ-095)."""

import asyncio
import json
from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials
from admin.test_connector_audit import ALL_COLUMNS, _rows
from admin.test_connector_config import JIRA, JIRA_CREDS, JIRA_URL
from admin.test_credentials import API_TOKEN, A, B, _app, _client, _stored
from admin.test_reconcile_confirm import CONFIRM, _run
from aiad.sync.scheduler import build_schedules, enqueue_due
from sync.conftest import worker_engine  # noqa: F401
from sync.test_incremental import _exec

TEAMOS = "/api/admin/connectors/teamos"
CONFIG = (
    "SELECT enabled, config::text FROM app.connector WHERE tenant_id = '{t}' AND source = '{s}'"
)
JOBS = "SELECT kind FROM app.job WHERE kind LIKE 'sync.%' AND payload->>'source' = '{s}'"
CREDENTIALS = "SELECT tenant_id FROM app.connector_credential WHERE source = '{s}' ORDER BY 1"


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:
    yield
    _exec(migrated_url, "DELETE FROM app.job WHERE kind LIKE 'sync.%'")
    _exec(migrated_url, "DELETE FROM app.sync_run WHERE source IN ('jira', 'notion')")
    _exec(migrated_url, "DELETE FROM raw.record WHERE source IN ('jira', 'notion')")


def _paused(url: str, tenant: str = A, source: str = "jira") -> list[object]:
    return [json.loads(c).get("paused") for _, c in _stored(url, CONFIG.format(t=tenant, s=source))]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-002")
async def test_req095_pause_and_resume_flip_paused_keep_enabled_and_write_one_audit_row_each(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"enabled": True, "projects": ["AIA"]})
        paused = await client.post(f"{JIRA}/pause")
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
        assert (paused.status_code, listed["jira"]["paused"], listed["jira"]["enabled"]) == (
            204,
            True,
            True,
        )
        assert _paused(migrated_url) == [True]
        resumed = await client.post(f"{JIRA}/resume")
    assert resumed.status_code == 204
    assert _paused(migrated_url) == [None]
    [(enabled, config)] = _stored(migrated_url, CONFIG.format(t=A, s="jira"))
    assert enabled is True
    assert json.loads(config)["projects"] == ["AIA"]  # the selection stays
    actions = [r[1:] for r in _rows(migrated_url)]
    assert ("connector.paused", "source=jira", "ok") in actions
    assert ("connector.resumed", "source=jira", "ok") in actions
    assert len([a for a in actions if a[0] in ("connector.paused", "connector.resumed")]) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.req("REQ-002")
async def test_req095_remove_access_deletes_the_credential_pauses_and_keeps_every_record(
    app_engine: AsyncEngine,
    worker_engine: AsyncEngine,  # noqa: F811
    migrated_url: str,
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"enabled": True, "projects": ["AIA"]})
    _exec(
        migrated_url,
        "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash)"
        " VALUES (:t, 'jira', 'issue', 'I-1', '{}', 'h')",
        t=A,
    )
    _exec(
        migrated_url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at)"
        " VALUES (:t, 'jira', 'backfill', 'success', now())",
        t=A,
    )
    async with _client(_app(app_engine, A)) as client:
        removed = await client.delete(f"{JIRA}/credentials")
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert removed.status_code == 204
    assert _stored(migrated_url, CREDENTIALS.format(s="jira")) == []
    assert _paused(migrated_url) == [True]
    assert listed["jira"]["hasCredentials"] is False
    assert listed["jira"]["enabled"] is True
    for table in ("raw.record", "app.sync_run"):
        assert _stored(migrated_url, f"SELECT 1 FROM {table} WHERE source = 'jira'") == [(1,)]  # noqa: S608
    assert [r[1:] for r in _rows(migrated_url)][-1] == (
        "connector.access_removed",
        "source=jira",
        "ok",
    )
    dumped = "".join(row for (row,) in _stored(migrated_url, ALL_COLUMNS))
    assert API_TOKEN not in dumped
    # Clear the reconcile that the config save above queued.
    _exec(migrated_url, "DELETE FROM app.job WHERE kind LIKE 'sync.%'")
    # The next scheduler tick queues nothing for the removed source.
    for schedule in build_schedules(60):
        await enqueue_due(worker_engine, schedule)
    assert _stored(migrated_url, JOBS.format(s="jira")) == []


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_remove_access_of_one_tenant_leaves_the_credential_of_the_other(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    for tenant in (A, B):
        await seed_credentials(app_engine, tenant, "jira", JIRA_CREDS, JIRA_URL)
    async with _client(_app(app_engine, A)) as client:
        assert (await client.delete(f"{JIRA}/credentials")).status_code == 204
    assert _stored(migrated_url, CREDENTIALS.format(s="jira")) == [(B,)]
    assert _paused(migrated_url, B) == [None]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_a_source_without_a_connector_row_gets_one_when_it_is_paused(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # TeamOS stores no connector row on connect: pause must create it, not update nothing.
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "notion", {"secret": API_TOKEN})
        assert _stored(migrated_url, CONFIG.format(t=A, s="notion")) == []
        assert (await client.post(f"{TEAMOS}/pause")).status_code == 204
        assert _paused(migrated_url, A, "notion") == [True]
        assert (await client.post(f"{TEAMOS}/resume")).status_code == 204
    assert _paused(migrated_url, A, "notion") == [None]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "pause"), ("POST", "resume"), ("DELETE", "credentials")],
)
async def test_req095_without_a_stored_credential_the_action_is_409_and_writes_nothing(
    app_engine: AsyncEngine, migrated_url: str, method: str, path: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        response = await client.request(method, f"{JIRA}/{path}")
    assert response.status_code == 409
    assert _stored(migrated_url, CONFIG.format(t=A, s="jira")) == []
    assert _rows(migrated_url) == []


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "pause"), ("POST", "resume"), ("DELETE", "credentials")],
)
async def test_req095_unknown_source_is_404_and_a_non_admin_is_403(
    app_engine: AsyncEngine, method: str, path: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (
            await client.request(method, f"/api/admin/connectors/nope/{path}")
        ).status_code == 404
    async with _client(_app(app_engine, A, roles=("management",))) as client:
        assert (await client.request(method, f"{JIRA}/{path}")).status_code == 403


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize("value", [True, False])
async def test_req095_put_config_does_not_accept_paused(
    app_engine: AsyncEngine, migrated_url: str, value: bool
) -> None:
    async with _client(_app(app_engine, A)) as client:
        response = await client.put(JIRA, json={"paused": value})
    assert response.status_code == 422
    assert _stored(migrated_url, CONFIG.format(t=A, s="jira")) == []


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_a_stored_pause_survives_a_config_save(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.post(f"{JIRA}/pause")
        assert (await client.put(JIRA, json={"projects": ["AIA"]})).status_code == 200
    assert _paused(migrated_url) == [True]


AUDIT_COUNT = "SELECT count(*) FROM app.audit_event WHERE step_type = 'admin_change'"


async def _paused_source(engine: AsyncEngine, client: httpx.AsyncClient) -> None:
    await seed_credentials(engine, A, "jira", JIRA_CREDS, JIRA_URL)
    await client.post(f"{JIRA}/pause")


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize(
    "body",
    [{"kind": "backfill", "startNow": True}, {"kind": "backfill"}, {"kind": "incremental"}],
)
async def test_req095_a_paused_source_gets_no_sync_queued_and_no_audit_row(
    app_engine: AsyncEngine, migrated_url: str, body: dict[str, object]
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await _paused_source(app_engine, client)
        before = _stored(migrated_url, AUDIT_COUNT)
        response = await client.post(f"{JIRA}/sync", json=body)
    assert response.status_code == 409
    assert response.json()["title"] == "Source paused"
    assert _stored(migrated_url, JOBS.format(s="jira")) == []
    assert _stored(migrated_url, AUDIT_COUNT) == before


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_a_paused_source_cannot_confirm_a_stopped_reconcile(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url)
    async with _client(_app(app_engine, A)) as client:
        await _paused_source(app_engine, client)
        before = _stored(migrated_url, AUDIT_COUNT)
        response = await client.post(CONFIRM, json={"runId": run_id})
    assert response.status_code == 409
    assert _stored(migrated_url, JOBS.format(s="jira")) == []
    assert _stored(migrated_url, AUDIT_COUNT) == before


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_saving_filters_of_a_paused_source_saves_them_and_queues_no_reconcile(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await _paused_source(app_engine, client)
        response = await client.put(JIRA, json={"projects": ["AIA"]})
        await client.post(f"{JIRA}/resume")
        again = await client.put(JIRA, json={"projects": ["BEE"]})
    assert (response.status_code, response.json()) == (200, {"reconcileQueued": False})
    assert again.json() == {"reconcileQueued": True}  # a resumed source queues as before
    assert _stored(migrated_url, JOBS.format(s="jira")) == [("sync.reconcile",)]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_a_remove_that_deletes_no_row_is_409_and_writes_no_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # The DELETE row count is the check, so the loser of two concurrent removes writes nothing.
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        first = await client.delete(f"{JIRA}/credentials")
        second = await client.delete(f"{JIRA}/credentials")
    assert (first.status_code, second.status_code) == (204, 409)
    removed = [r for r in _rows(migrated_url) if r[1] == "connector.access_removed"]
    assert len(removed) == 1


async def _while_holding(
    url: str, hold: str, probe: str, request: asyncio.Future[httpx.Response]
) -> None:
    """Hold `hold` in an open transaction, let the API call reach the database, then run `probe`.

    The probe runs with a short lock timeout: it fails when the API call holds a lock it needs.
    """
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(text(hold))
            await asyncio.sleep(0.7)  # the API call now waits on a lock, or has taken its own
            conn.execute(text("SET LOCAL lock_timeout = '300ms'"))
            conn.execute(text(probe))
    finally:
        engine.dispose()
    assert (await request).status_code in (204, 409)


LOCK_CONNECTOR = "SELECT 1 FROM app.connector WHERE source = 'jira' FOR UPDATE"
TOUCH_CREDENTIAL = "UPDATE app.connector_credential SET updated_at = now() WHERE source = 'jira'"


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize(("method", "path"), [("DELETE", "credentials"), ("POST", "resume")])
async def test_req095_remove_and_resume_lock_the_connector_row_before_the_credential_row(
    app_engine: AsyncEngine, migrated_url: str, method: str, path: str
) -> None:
    # connect_connector locks the connector row, then writes the credential. While such a
    # transaction is open, remove and resume must wait on the connector row and leave the
    # credential row free; the other lock order can deadlock (40P01).
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "jira", JIRA_CREDS, JIRA_URL)
        await client.put(JIRA, json={"projects": ["AIA"]})  # creates the connector row
        call = asyncio.ensure_future(client.request(method, f"{JIRA}/{path}"))
        try:
            await _while_holding(migrated_url, LOCK_CONNECTOR, TOUCH_CREDENTIAL, call)
        except OperationalError as error:  # pragma: no cover - only without the lock
            await call
            raise AssertionError("the call took the credential lock first") from error


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_resume_waits_for_an_open_remove_and_then_sees_the_removal(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # TeamOS has no connector row, so only the credential row is locked: a plain SELECT would
    # still see the old row and resume a source that has no credential left (FOR SHARE).
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "notion", {"secret": API_TOKEN})
        engine = create_engine(migrated_url)
        try:
            with engine.begin() as conn:
                conn.execute(text("DELETE FROM app.connector_credential WHERE source = 'notion'"))
                call = asyncio.ensure_future(client.post(f"{TEAMOS}/resume"))
                await asyncio.sleep(0.7)
                assert not call.done()  # waiting on the row lock of the open remove
        finally:
            engine.dispose()
        response = await call
    assert response.status_code == 409
