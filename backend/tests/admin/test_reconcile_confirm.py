"""Confirm a reconcile that the mass-delete guard stopped (AIAD-352, REQ-009, REQ-058)."""

import json
import uuid
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from admin.credentials_helper import seed_credentials
from admin.test_connector_config import JIRA_CREDS, JIRA_URL
from admin.test_credentials import _COOKIES, A, B, _app, _client, _stored
from aiad.sync import queue
from aiad.sync.reconcile import MassDeleteStopped, make_reconcile_handler, run_reconcile
from aiad.sync.scheduler import RECONCILE
from aiad.sync.worker import process
from db.conftest import owner_url  # noqa: F401
from sync.conftest import opened, role_url
from sync.test_reconcile import RAW_INSERT, Listing

STOPPED = "/api/admin/connectors/jira/reconcile/stopped"
CONFIRM = "/api/admin/connectors/jira/reconcile/confirm"
TEAMOS_CONFIRM = "/api/admin/connectors/teamos/reconcile/confirm"
JOBS = (
    "SELECT tenant_id, lane, kind, dedupe_key, payload FROM app.job WHERE kind = 'sync.reconcile'"
)
AUDIT = (
    "SELECT tool_name, input_summary FROM app.audit_event"
    " WHERE tenant_id = '{t}' AND step_type = 'admin_change'"
    " AND tool_name LIKE 'connector.cleanup%'"
)
COUNTS = {"issue": {"stored": 30, "toDelete": 9, "deleted": 0}}


@pytest.fixture(autouse=True)
def _clean_runs(migrated_url: str) -> Iterator[None]:
    def wipe() -> None:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM app.sync_run WHERE tenant_id IN (:a, :b)"), {"a": A, "b": B}
            )
            conn.execute(
                text("DELETE FROM raw.record WHERE tenant_id IN (:a, :b)"), {"a": A, "b": B}
            )
        engine.dispose()

    wipe()
    yield
    wipe()


def _run(
    url: str,
    tenant: str = A,
    source: str = "jira",
    *,
    ago: int = 0,
    status: str = "failed",
    error: str | None = "MassDeleteStopped",
    counts: dict[str, Any] | None = None,
) -> str:
    run_id = str(uuid.uuid4())
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.sync_run (id, tenant_id, source, job_type, started_at, status,"
                 " error, counts, ended_at) VALUES (:id, :t, :s, 'reconcile',"
                " now() - make_interval(mins => :ago), :st, :e, CAST(:c AS jsonb),"
                " now() - make_interval(mins => :ago))"
            ),
            {"id": run_id, "t": tenant, "s": source, "ago": ago, "st": status, "e": error,
             "c": json.dumps(COUNTS if counts is None else counts)},
        )  # fmt: skip
    engine.dispose()
    return run_id


async def _save(engine: AsyncEngine, source: str = "jira") -> None:
    if source == "jira":
        await seed_credentials(engine, A, "jira", JIRA_CREDS, JIRA_URL)
    else:
        await seed_credentials(engine, A, source, {"secret": "synthetic-token-0001"})


def _jobs(url: str) -> list[Any]:
    return _stored(url, JOBS)


@pytest.mark.integration
@pytest.mark.req("REQ-058")
async def test_req058_the_stopped_run_is_shown_with_the_counts_per_entity(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    older = _run(migrated_url, ago=10, status="success", error=None, counts={})
    run_id = _run(migrated_url, ago=1)
    assert older != run_id
    async with _client(_app(app_engine, A)) as client:
        response = await client.get(STOPPED)
    body = response.json()
    assert response.status_code == 200
    assert body["runId"] == run_id
    assert body["entities"] == {"issue": {"stored": 30, "toDelete": 9}}
    assert body["startedAt"]


@pytest.mark.integration
@pytest.mark.req("REQ-058")
@pytest.mark.parametrize("newest", ["success", "none", "other_source", "other_tenant", "unknown"])
async def test_req058_no_stopped_run_answers_404(
    app_engine: AsyncEngine, migrated_url: str, newest: str
) -> None:
    path = STOPPED
    if newest == "success":
        _run(migrated_url, ago=5)
        _run(migrated_url, ago=1, status="success", error=None, counts={})
    elif newest == "other_source":
        _run(migrated_url, source="moco")
    elif newest == "other_tenant":
        _run(migrated_url, tenant=B)
    elif newest == "unknown":
        path = "/api/admin/connectors/nope/reconcile/stopped"
    async with _client(_app(app_engine, A)) as client:
        assert (await client.get(path)).status_code == 404


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-010")
@pytest.mark.req("REQ-002")
async def test_req009_confirming_queues_one_reconcile_job_and_one_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url)
    async with _client(_app(app_engine, A)) as client:
        await _save(app_engine)
        response = await client.post(CONFIRM, json={"runId": run_id})
    assert (response.status_code, response.json()) == (202, {"queued": True})
    payload = {"source": "jira", "confirmedRunId": run_id}
    assert _jobs(migrated_url) == [(A, "high", "sync.reconcile", "reconcile:jira", payload)]
    assert _stored(migrated_url, AUDIT.format(t=A)) == [
        ("connector.cleanup_confirmed", "source=jira")
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-010")
async def test_req010_teamos_in_the_path_says_notion_in_the_job(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url, source="notion")
    async with _client(_app(app_engine, A)) as client:
        await _save(app_engine, "notion")
        response = await client.post(TEAMOS_CONFIRM, json={"runId": run_id})
    assert response.status_code == 202
    payload = {"source": "notion", "confirmedRunId": run_id}
    assert _jobs(migrated_url) == [(A, "high", "sync.reconcile", "reconcile:notion", payload)]
    assert _stored(migrated_url, AUDIT.format(t=A)) == [
        ("connector.cleanup_confirmed", "source=teamos")
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.parametrize(
    ("case", "expected"),
    [("older", 409), ("not_stopped", 409), ("other_source", 404), ("other_tenant", 404)],
)
async def test_req009_a_run_that_is_not_confirmable_adds_no_job(
    app_engine: AsyncEngine, migrated_url: str, case: str, expected: int
) -> None:
    if case == "older":
        run_id = _run(migrated_url, ago=10)
        _run(migrated_url, ago=1, status="success", error=None, counts={})
    elif case == "not_stopped":
        run_id = _run(migrated_url, status="failed", error="Timeout", counts={})
    elif case == "other_source":
        run_id = _run(migrated_url, source="moco")
    else:
        run_id = _run(migrated_url, tenant=B)
    async with _client(_app(app_engine, A)) as client:
        await _save(app_engine)
        response = await client.post(CONFIRM, json={"runId": run_id})
    assert response.status_code == expected
    assert _jobs(migrated_url) == []
    assert _stored(migrated_url, AUDIT.format(t=A)) == []


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_an_open_reconcile_job_blocks_the_confirmation_and_stays_unchanged(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url)
    async with _client(_app(app_engine, A)) as client:
        await _save(app_engine)
        assert (
            await client.post("/api/admin/connectors/jira/sync", json={"kind": "reconcile"})
        ).status_code == 202
        before = _jobs(migrated_url)
        response = await client.post(CONFIRM, json={"runId": run_id})
    assert response.status_code == 409
    assert "already queued" in response.json()["detail"]
    assert _jobs(migrated_url) == before
    assert before[0][4] == {"source": "jira"}
    assert _stored(migrated_url, AUDIT.format(t=A)) == []


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_confirming_needs_saved_credentials_and_a_uuid(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url)
    async with _client(_app(app_engine, A)) as client:
        no_creds = await client.post(CONFIRM, json={"runId": run_id})
        bad = await client.post(CONFIRM, json={"runId": "not-a-uuid"})
        extra = await client.post(CONFIRM, json={"runId": run_id, "x": 1})
    assert no_creds.status_code == 409
    assert no_creds.json()["detail"] == "Save credentials for this source first."
    assert (bad.status_code, extra.status_code) == (422, 422)
    assert _jobs(migrated_url) == []


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_a_management_user_and_a_call_without_csrf_are_refused(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_id = _run(migrated_url)
    async with _client(_app(app_engine, A, roles=("management",))) as client:
        assert (await client.get(STOPPED)).status_code == 403
        assert (await client.post(CONFIRM, json={"runId": run_id})).status_code == 403
    await _save(app_engine)
    bare = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_app(app_engine, A)),
        base_url="http://test",
        cookies=_COOKIES,
    )
    async with bare:
        assert (await bare.post(CONFIRM, json={"runId": run_id})).status_code == 403
    assert _jobs(migrated_url) == []


@pytest.mark.integration
@pytest.mark.req("REQ-009")
async def test_req009_an_admin_confirmation_deletes_through_the_worker_and_ends_success(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    ids = [f"i{n:02d}" for n in range(30)]
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        for source_id in ids:
            conn.execute(text(RAW_INSERT), {"t": A, "s": "jira", "e": "issue", "i": source_id})
    owner.dispose()
    worker = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1)
    listing = Listing("jira", ("issue",), {"issue": set(ids[9:])})
    try:
        with pytest.raises(MassDeleteStopped):
            await run_reconcile(worker, A, "jira", opened(listing), max_delete_percent=20)
        async with _client(_app(app_engine, A)) as client:
            await _save(app_engine)
            shown = (await client.get(STOPPED)).json()
            assert shown["entities"] == {"issue": {"stored": 30, "toDelete": 9}}
            confirm = await client.post(CONFIRM, json={"runId": shown["runId"]})
        assert confirm.status_code == 202
        handler = make_reconcile_handler(worker, opened(listing), 20)
        job = await queue.claim(worker, "w1", ("high", "low"), timedelta(minutes=5))
        assert job is not None
        await process(worker, {RECONCILE: handler}, job, timedelta(minutes=5))
    finally:
        await worker.dispose()
    left = _stored(
        migrated_url,
        f"SELECT source_id FROM raw.record WHERE tenant_id = '{A}' AND source = 'jira' ORDER BY 1",  # noqa: S608
    )
    assert [r[0] for r in left] == ids[9:]
    runs = _stored(
        migrated_url,
        f"SELECT status FROM app.sync_run WHERE tenant_id = '{A}' AND job_type = 'reconcile'"  # noqa: S608
        " ORDER BY started_at, id",
    )
    assert [r[0] for r in runs] == ["failed", "success"]


@pytest.mark.integration
@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-098")
async def test_req009_a_stopped_asana_reconcile_shows_the_counts_of_projects_and_tasks(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    ids = [f"80{n:02d}" for n in range(30)]
    for task in ids:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            conn.execute(
                text(RAW_INSERT.replace(":s", "'asana'").replace(":e", "'task'")),
                {"t": A, "i": task},
            )
        engine.dispose()
    worker = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1)
    try:
        listing = Listing("asana", ("project", "task"), {"project": set(), "task": set(ids[9:])})
        with pytest.raises(MassDeleteStopped):
            await run_reconcile(worker, A, "asana", opened(listing), max_delete_percent=20)
    finally:
        await worker.dispose()
    async with _client(_app(app_engine, A)) as client:
        response = await client.get("/api/admin/connectors/asana/reconcile/stopped")
    assert response.status_code == 200
    assert response.json()["entities"] == {
        "project": {"stored": 0, "toDelete": 0},
        "task": {"stored": 30, "toDelete": 9},
    }
