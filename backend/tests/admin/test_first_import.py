from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_moco
from admin.test_credentials import A, _app, _client, _stored
from aiad.sync.queue import enqueue

SYNC = "/api/admin/connectors/moco/sync"
WINDOW = "/api/admin/connectors/first-import-window"
JOBS = "SELECT lane, status, run_after FROM app.job WHERE kind = 'sync.backfill'"
AUDIT = (
    "SELECT tool_name, input_summary FROM app.audit_event"
    " WHERE step_type = 'admin_change' AND tool_name = 'connector.import_started_now'"
)
# 10:00 and 20:00 Europe/Berlin on a December day (UTC+1).
MORNING = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
EVENING = datetime(2026, 12, 8, 19, 0, tzinfo=UTC)
CLOSE = datetime(2026, 12, 8, 17, 0, tzinfo=UTC)  # 18:00 Berlin


def _at(monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    monkeypatch.setattr("aiad.admin.connectors._now", lambda: now)


def _assert_due_now(jobs: list[Any]) -> None:
    """One queued low-lane job whose run_after is database time, not later than now."""
    assert [(lane, status) for lane, status, _ in jobs] == [("low", "queued")]
    assert jobs[0][2] <= datetime.now(UTC)
    assert jobs[0][2] != CLOSE


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _run(url: str, status: str) -> None:
    _exec(
        url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at, error)"
        " VALUES (:t, 'moco', 'backfill', :s, now(), CASE WHEN :s = 'failed' THEN 'Boom' END)",
        t=A,
        s=status,
    )


@pytest.fixture(autouse=True)
def _clean_runs(migrated_url: str) -> Iterator[None]:
    yield
    _exec(migrated_url, "DELETE FROM app.sync_run WHERE source = 'moco' AND job_type = 'backfill'")


async def _post(engine: AsyncEngine, client: Any, **body: Any) -> Any:
    await seed_moco(engine)
    return await client.post(SYNC, json=body)


@pytest.mark.integration
@pytest.mark.req("REQ-092")
@pytest.mark.req("REQ-012")
async def test_req092_backfill_at_10_waits_for_18_without_start_now(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    async with _client(_app(app_engine, A)) as client:
        assert (await _post(app_engine, client)).status_code == 202
    assert _stored(migrated_url, JOBS) == [("low", "queued", CLOSE)]
    assert _stored(migrated_url, AUDIT) == []


@pytest.mark.integration
@pytest.mark.req("REQ-092")
@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-012")
async def test_req092_start_now_on_a_first_import_queues_one_low_job_and_one_audit_row(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    async with _client(_app(app_engine, A)) as client:
        response = await _post(app_engine, client, startNow=True)
    assert (response.status_code, response.json()) == (202, {"queued": True})
    _assert_due_now(_stored(migrated_url, JOBS))
    assert _stored(migrated_url, AUDIT) == [("connector.import_started_now", "source=moco")]


@pytest.mark.integration
@pytest.mark.req("REQ-092")
@pytest.mark.req("REQ-012")
async def test_req092_start_now_moves_a_waiting_job_and_keeps_one_job(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    async with _client(_app(app_engine, A)) as client:
        assert (await _post(app_engine, client)).status_code == 202
        response = await client.post(SYNC, json={"startNow": True})
    assert (response.status_code, response.json()) == (202, {"queued": False})
    _assert_due_now(_stored(migrated_url, JOBS))
    assert len(_stored(migrated_url, AUDIT)) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_start_now_gives_409_for_a_running_backfill(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    async with _client(_app(app_engine, A)) as client:
        assert (await _post(app_engine, client)).status_code == 202
        _exec(
            migrated_url,
            "UPDATE app.job SET status = 'running', locked_by = 'w',"
            " locked_until = now() + interval '1 hour'"
            " WHERE kind = 'sync.backfill'",
        )
        response = await client.post(SYNC, json={"startNow": True})
    assert response.status_code == 409
    assert _stored(migrated_url, AUDIT) == []


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_start_now_gives_409_after_a_successful_backfill(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    _run(migrated_url, "success")
    async with _client(_app(app_engine, A)) as client:
        response = await _post(app_engine, client, startNow=True)
    assert response.status_code == 409
    assert _stored(migrated_url, JOBS) == []
    assert _stored(migrated_url, AUDIT) == []


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_a_failed_earlier_backfill_is_still_a_first_import(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _at(monkeypatch, MORNING)
    _run(migrated_url, "failed")
    async with _client(_app(app_engine, A)) as client:
        response = await _post(app_engine, client, startNow=True)
    assert response.status_code == 202


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_start_now_with_another_kind_gives_422(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        response = await _post(app_engine, client, kind="incremental", startNow=True)
    assert response.status_code == 422
    assert _stored(migrated_url, "SELECT 1 FROM app.job WHERE kind LIKE 'sync.%'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_first_import_window_reports_inside_and_outside_business_hours(
    app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _client(_app(app_engine, A)) as client:
        _at(monkeypatch, MORNING)
        inside = (await client.get(WINDOW)).json()
        _at(monkeypatch, EVENING)
        outside = (await client.get(WINDOW)).json()
    assert inside["insideBusinessHours"] is True
    assert datetime.fromisoformat(inside["startsAt"]) == CLOSE
    assert inside["startsAt"].endswith("+01:00")
    assert outside["insideBusinessHours"] is False
    assert datetime.fromisoformat(outside["startsAt"]) == EVENING


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_first_import_window_needs_an_admin(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine, A, roles=("management",))) as client:
        assert (await client.get(WINDOW)).status_code == 403


@pytest.mark.integration
@pytest.mark.req("REQ-092")
@pytest.mark.req("REQ-012")
async def test_req092_summer_business_hours_use_utc_plus_2(
    app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    morning = datetime(2026, 7, 8, 8, 0, tzinfo=UTC)  # 10:00 Berlin
    evening = datetime(2026, 7, 8, 18, 0, tzinfo=UTC)  # 20:00 Berlin
    async with _client(_app(app_engine, A)) as client:
        _at(monkeypatch, morning)
        inside = (await client.get(WINDOW)).json()
        _at(monkeypatch, evening)
        outside = (await client.get(WINDOW)).json()
    assert inside["insideBusinessHours"] is True
    assert datetime.fromisoformat(inside["startsAt"]) == datetime(2026, 7, 8, 16, 0, tzinfo=UTC)
    assert inside["startsAt"].endswith("+02:00")
    assert outside["insideBusinessHours"] is False


@pytest.mark.integration
@pytest.mark.req("REQ-092")
async def test_req092_a_job_queued_during_start_now_is_moved_to_now(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A normal queue wins the insert race: start-now still moves its job and audits."""
    real = enqueue

    async def interleaved(*args: Any, **kwargs: Any) -> bool:
        await real(*args, **{**kwargs, "run_after": CLOSE})
        return False  # the dedupe key conflicted

    monkeypatch.setattr("aiad.sync.backfill.enqueue", interleaved)
    async with _client(_app(app_engine, A)) as client:
        response = await _post(app_engine, client, startNow=True)
    assert (response.status_code, response.json()) == (202, {"queued": False})
    _assert_due_now(_stored(migrated_url, JOBS))
    assert len(_stored(migrated_url, AUDIT)) == 1
