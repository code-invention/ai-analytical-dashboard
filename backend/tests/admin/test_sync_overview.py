from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials, seed_moco
from admin.test_credentials import A, B, _app, _client
from aiad.admin.access_messages import GENERAL_FAILURE, run_failure
from aiad.sync.queue import enqueue
from aiad.tenancy.context import TenantContext, tenant_session

LIST = "/api/admin/connectors"
RUNS = "/api/admin/sync-runs"
T0 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _run(
    url: str,
    tenant: str,
    kind: str,
    status: str,
    minute: int,
    error: str | None = None,
    source: str = "moco",
    ended: bool = True,
) -> None:
    _exec(
        url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type, status, started_at, ended_at,"
        " error, counts) VALUES (:t, :src, :k, :s, :a, :b, :e,"
        ' CAST(\'{"person": {"read": 2}}\' AS jsonb))',
        t=tenant,
        src=source,
        k=kind,
        s=status,
        a=T0 + timedelta(minutes=minute),
        b=T0 + timedelta(minutes=minute, seconds=5) if ended else None,
        e=error,
    )


def _record(url: str, tenant: str, entity: str, n: int, source: str = "moco") -> None:
    for i in range(n):
        _exec(
            url,
            "INSERT INTO raw.record (tenant_id, source, entity, source_id, payload, payload_hash)"
            " VALUES (:t, :src, :e, :i, '{}', 'h')",
            t=tenant,
            src=source,
            e=entity,
            i=f"s-{entity}-{i}",
        )


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:
    yield
    _exec(migrated_url, "DELETE FROM app.sync_run WHERE source IN ('moco', 'notion', 'asana')")
    _exec(migrated_url, "DELETE FROM raw.record WHERE source IN ('moco', 'notion', 'asana')")


async def _card(client: Any, source: str = "moco") -> dict[str, Any]:
    response = await client.get(LIST)
    assert response.status_code == 200
    card: dict[str, Any] = next(c for c in response.json() if c["source"] == source)
    return card


_moco = _card


@pytest.mark.integration
@pytest.mark.req("REQ-088")
async def test_req088_status_not_connected_sync_failed_and_connected(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await _moco(client))["status"] == "not_connected"
        await seed_moco(app_engine)
        assert (await _moco(client))["status"] == "connected"
        _run(migrated_url, A, "incremental", "success", 0)
        assert (await _moco(client))["status"] == "connected"
        _run(migrated_url, A, "reconcile", "failed", 10, "RateLimitedError")
        card = await _moco(client)
    assert card["status"] == "sync_failed"
    assert card["lastSuccessAt"] == (T0 + timedelta(seconds=5)).isoformat()
    assert card["lastRun"]["kind"] == "reconcile"
    assert card["lastRun"]["failureClass"] == "rate_limited"
    assert card["lastRun"]["durationMs"] == 5000
    assert "RateLimitedError" not in str(card)
    assert card["paused"] is False


@pytest.mark.integration
@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-053")
async def test_req088_counts_hold_the_rows_of_the_tenant_only(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _record(migrated_url, A, "time_entry", 3)
    _record(migrated_url, A, "person", 2)
    _record(migrated_url, B, "time_entry", 7)
    async with _client(_app(app_engine, A)) as client:
        assert (await _moco(client))["counts"] == {"time_entry": 3, "person": 2}
    async with _client(_app(app_engine, B)) as client:
        assert (await _moco(client))["counts"] == {"time_entry": 7}


@pytest.mark.integration
@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-098")
async def test_req088_the_asana_card_counts_the_projects_and_the_tasks_of_the_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # Another test file can leave Asana rows: the counts start from none.
    _exec(migrated_url, "DELETE FROM raw.record WHERE source = 'asana'")
    _record(migrated_url, A, "project", 2, source="asana")
    _record(migrated_url, A, "task", 5, source="asana")
    _record(migrated_url, B, "task", 4, source="asana")
    async with _client(_app(app_engine, A)) as client:
        assert (await _card(client, "asana"))["counts"] == {"project": 2, "task": 5}
    async with _client(_app(app_engine, B)) as client:
        assert (await _card(client, "asana"))["counts"] == {"task": 4}


@pytest.mark.integration
@pytest.mark.req("REQ-088")
async def test_req088_first_import_scheduled_running_succeeded_and_failed(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    run_after = datetime(2099, 1, 1, tzinfo=UTC)
    async with tenant_session(app_engine, TenantContext(A, "u-1", ("admin",))) as session:
        await enqueue(
            session, A, "sync.backfill", "low", payload={"source": "moco"}, run_after=run_after
        )
    async with _client(_app(app_engine, A)) as client:
        first = (await _moco(client))["firstImport"]
        assert (first["state"], first["runAfter"]) == ("scheduled", run_after.isoformat())
        _exec(
            migrated_url,
            "UPDATE app.job SET status = 'running', attempts = 1, locked_by = 'w1',"
            " locked_until = now() + interval '5 minutes', started_at = now()"
            " WHERE kind = 'sync.backfill'",
        )
        assert (await _moco(client))["firstImport"]["state"] == "running"
        _exec(migrated_url, "DELETE FROM app.job WHERE kind = 'sync.backfill'")
        assert (await _moco(client))["firstImport"]["state"] == "none"
        _run(migrated_url, A, "backfill", "failed", 1, "Boom")
        assert (await _moco(client))["firstImport"]["state"] == "failed"
        _run(migrated_url, A, "backfill", "success", 2)
        done = (await _moco(client))["firstImport"]
    assert (done["state"], done["counts"]) == ("succeeded", {"person": 2})
    assert done["endedAt"] == (T0 + timedelta(minutes=2, seconds=5)).isoformat()
    assert done["message"] is None


@pytest.mark.integration
@pytest.mark.req("REQ-088")
async def test_req088_a_failed_first_import_keeps_its_cause_after_a_later_reconcile_succeeds(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # AIAD-527: the nightly reconcile succeeds after the first import failed. The card is
    # "connected", and the first import still names its cause, not a generic sentence.
    _run(migrated_url, A, "backfill", "failed", 0, "SourceAccessRejected")
    _run(migrated_url, A, "reconcile", "success", 10)
    async with _client(_app(app_engine, A)) as client:
        await seed_moco(app_engine)
        card = await _moco(client)
    assert card["status"] == "connected"
    assert card["lastRun"]["message"] is None
    first = card["firstImport"]
    assert first["state"] == "failed"
    assert first["message"] == run_failure("moco", "SourceAccessRejected")[1]
    assert "SourceAccessRejected" not in str(card)


SIGN_IN_REFUSED = (
    '{} refused a request of AIAD. Open "Manage" and select "Test again" to see the cause.'
)


@pytest.mark.integration
@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-099")
async def test_req088_a_sign_in_source_gets_no_token_advice_for_a_refused_request(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # AIAD-528: a sign-in has no token to copy. The card, the first import and the run list
    # send the Admin to the access test, which names what the source refuses (AIAD-539).
    copy_advice = "Asana did not accept the token. Copy the whole token again from Asana."
    sign_in = SIGN_IN_REFUSED.format("Asana")
    _run(migrated_url, A, "backfill", "failed", 0, "SourceAccessRejected", source="asana")
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "asana", {"secret": "synthetic-token-0528"})
        with_key = await _card(client, "asana")
        key_rows = (await client.get(RUNS, params={"source": "asana"})).json()
        _exec(
            migrated_url,
            "UPDATE app.connector_credential SET kind = 'oauth' WHERE source = 'asana'",
        )
        card = await _card(client, "asana")
        rows = (await client.get(RUNS, params={"source": "asana"})).json()
        every = (await client.get(RUNS)).json()
    assert with_key["lastRun"]["message"] == with_key["firstImport"]["message"] == copy_advice
    assert key_rows[0]["message"] == copy_advice
    assert card["status"] == "sync_failed"
    assert card["lastRun"]["failureClass"] == "access_rejected"
    assert card["lastRun"]["message"] == card["firstImport"]["message"] == sign_in
    assert (rows[0]["failureClass"], rows[0]["message"]) == ("access_rejected", sign_in)
    assert every[0]["message"] == sign_in


@pytest.mark.integration
@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-096")
async def test_req088_a_refused_notion_sign_in_gets_the_sentence_under_both_source_names(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    # Notion is `notion` in the stored rows and `teamos` in the API. The kind of the stored
    # access must reach the sentence through both names.
    sign_in = SIGN_IN_REFUSED.format("Notion")
    _run(migrated_url, A, "backfill", "failed", 0, "SourceAccessRejected", source="notion")
    async with _client(_app(app_engine, A)) as client:
        await seed_credentials(app_engine, A, "notion", {"secret": "synthetic-token-0528"})
        _exec(
            migrated_url,
            "UPDATE app.connector_credential SET kind = 'oauth' WHERE source = 'notion'",
        )
        card = await _card(client, "teamos")
        rows = (await client.get(RUNS, params={"source": "teamos"})).json()
    assert card["lastRun"]["message"] == card["firstImport"]["message"] == sign_in
    assert (rows[0]["source"], rows[0]["message"]) == ("teamos", sign_in)


@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-099")
@pytest.mark.parametrize(
    ("source", "name"),
    [("asana", "Asana"), ("teamos", "Notion"), ("jira", "Jira"), ("hubspot", "HubSpot")],
)
def test_req088_the_sentence_of_a_refused_sign_in_names_the_source_and_no_token(
    source: str, name: str
) -> None:
    failure = run_failure(source, "SourceAccessRejected", signed_in=True)
    assert failure == ("access_rejected", SIGN_IN_REFUSED.format(name))
    assert "token" not in failure[1]
    assert "key" not in failure[1]


@pytest.mark.req("REQ-088")
@pytest.mark.parametrize(
    "error", ["RateLimitedError", "SourceAccessEnded", "MassDeleteStopped", "ValueError", None]
)
def test_req088_a_sign_in_changes_no_other_failure_sentence(error: str | None) -> None:
    assert run_failure("asana", error, signed_in=True) == run_failure("asana", error)


@pytest.mark.integration
@pytest.mark.req("REQ-058")
async def test_req058_runs_list_returns_the_newest_limit_and_hides_the_error_text(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    for minute in range(30):
        _run(
            migrated_url,
            A,
            "incremental",
            "failed" if minute == 29 else "success",
            minute,
            ("SecretLeakError" if minute == 29 else None),
        )
    async with _client(_app(app_engine, A)) as client:
        rows = (await client.get(RUNS, params={"source": "moco", "limit": 20})).json()
        default = (await client.get(RUNS)).json()
        assert (await client.get(RUNS, params={"limit": 101})).status_code == 422
        assert (await client.get(RUNS, params={"source": "nope"})).status_code == 404
    assert len(rows) == len(default) == 20
    assert rows[0]["startedAt"] == (T0 + timedelta(minutes=29)).isoformat()
    assert rows[0]["failureClass"] == GENERAL_FAILURE
    assert "SecretLeakError" not in str(rows)
    assert rows[19]["startedAt"] == (T0 + timedelta(minutes=10)).isoformat()


@pytest.mark.integration
@pytest.mark.req("REQ-088")
async def test_req088_only_admin_and_the_function_needs_the_admin_role(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.get(LIST)).status_code == 403
        assert (await client.get(RUNS)).status_code == 403
    async with tenant_session(app_engine, TenantContext(A, "u-1", ("management",))) as session:
        with pytest.raises(Exception, match="role admin required"):
            await session.execute(text("SELECT * FROM core.admin_source_counts()"))


@pytest.mark.req("REQ-088")
@pytest.mark.parametrize(
    ("error", "failure_class"),
    [
        ("RateLimitedError", "rate_limited"),
        ("SourceAccessRejected", "access_rejected"),
        ("HTTPStatusError", "sync_failed"),
        ("MassDeleteStopped", "cleanup_stopped"),
        ("ValueError", "sync_failed"),
        (None, "sync_failed"),
    ],
)
def test_req088_failure_class_and_message_of_a_stored_error(
    error: str | None, failure_class: str
) -> None:
    got_class, message = run_failure("moco", error)
    assert got_class == failure_class
    assert (error or "-") not in message


@pytest.mark.integration
@pytest.mark.req("REQ-088")
async def test_req088_a_running_retry_keeps_the_cause_of_the_failed_run(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _run(migrated_url, A, "backfill", "failed", 0, "RateLimitedError")
    _run(migrated_url, A, "backfill", "running", 10, ended=False)
    async with _client(_app(app_engine, A)) as client:
        await seed_moco(app_engine)
        card = await _moco(client)
    assert card["status"] == "sync_failed"
    assert card["lastRun"]["status"] == "running"
    assert card["lastRun"]["failureClass"] == "rate_limited"
    assert "MOCO" in card["lastRun"]["message"]


@pytest.mark.integration
@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-058")
async def test_req088_the_teamos_api_name_maps_to_the_notion_tables(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _run(migrated_url, A, "backfill", "success", 0, source="notion")
    _record(migrated_url, A, "project", 4, source="notion")
    run_after = datetime(2099, 1, 1, tzinfo=UTC)
    async with tenant_session(app_engine, TenantContext(A, "u-1", ("admin",))) as session:
        await enqueue(
            session, A, "sync.backfill", "low", payload={"source": "notion"}, run_after=run_after
        )
    async with _client(_app(app_engine, A)) as client:
        card = await _card(client, "teamos")
        rows = (await client.get(RUNS, params={"source": "teamos"})).json()
        assert not any(c["source"] == "notion" for c in (await client.get(LIST)).json())
    assert card["counts"] == {"project": 4}
    assert card["lastRun"]["kind"] == "backfill"
    assert card["firstImport"]["state"] == "scheduled"
    assert [(r["source"], r["kind"]) for r in rows] == [("teamos", "backfill")]
