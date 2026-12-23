from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync import hooks
from aiad.sync.access_check import AccessCheck
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage
from aiad.sync.incremental import (
    SYNC_SINCE_SAFETY_MARGIN,
    make_incremental_handler,
    run_incremental,
)
from aiad.sync.queue import Job
from aiad.sync.scheduler import INCREMENTAL, build_scheduler, build_schedules, enqueue_due
from aiad.tenancy.worker import run_job
from sync.conftest import OTHER_TENANT, TENANT, opened
from sync.fake import ALLOWLIST

PAGES = 4
RECORDS = "SELECT entity, source_id FROM raw.record WHERE source = :s ORDER BY 1, 2"
RUNS = (
    "SELECT * FROM app.sync_run WHERE source = :s AND job_type = 'incremental' ORDER BY started_at"
)
CURSOR = "SELECT cursor_value FROM app.sync_cursor WHERE source = :s AND job_type = 'incremental'"
JOBS = "SELECT dedupe_key FROM app.job WHERE kind = 'sync.incremental' AND payload->>'source' = :s"
BACKFILL_RUN = (
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at, error)"
    " VALUES (:t, :s, 'backfill', :st, now(), CASE WHEN :st = 'failed' THEN 'Boom' END)"
)


class Killed(Exception):  # noqa: N818 - stands for a crash, not an error to handle
    pass


class PagedConnector:
    """PAGES pages of one issue each; cursor "p<n>" starts at page n."""

    def __init__(self, source: str, kill_after: int | None = None) -> None:
        self._description = ConnectorDescription(source, {"issue": ALLOWLIST})
        self.kill_after = kill_after
        self.cursors: list[str | None] = []
        self.sinces: list[datetime | None] = []

    def describe(self) -> ConnectorDescription:
        return self._description

    async def check_access(self) -> AccessCheck:
        return AccessCheck(True, None, None, ())

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        raise NotImplementedError

    async def incremental(
        self, cursor: str | None, since: datetime | None
    ) -> AsyncIterator[SyncPage]:
        self.cursors.append(cursor)
        self.sinces.append(since)
        for n in range(int(cursor[1:]) if cursor else 1, PAGES + 1):
            if self.kill_after is not None and n > self.kill_after:
                raise Killed
            record = RawRecord("issue", f"I-{n}", {"key": f"I-{n}", "status": "Open"})
            yield SyncPage([record], f"p{n + 1}" if n < PAGES else None)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        return {}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {}


def _rows(url: str, sql: str, **params: Any) -> list[Any]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = list(conn.execute(text(sql), params).mappings())
    engine.dispose()
    return rows


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _connector(url: str, source: str, *, backfilled: bool = True) -> None:
    _exec(
        url,
        "INSERT INTO app.connector (tenant_id, source, enabled) VALUES (:t, :s, true)",
        t=TENANT,
        s=source,
    )
    if backfilled:
        _exec(url, BACKFILL_RUN, t=TENANT, s=source, st="success")


@pytest.fixture(autouse=True)
def _clean_jobs(migrated_url: str) -> Iterator[None]:
    yield
    _exec(
        migrated_url,
        "DELETE FROM app.job"
        " WHERE kind IN ('sync.incremental', 'dashboards.seed', 'dashboards.seed_app')",
    )


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_run_after_a_failure_resumes_from_the_last_cursor_and_shows_it(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    with pytest.raises(Killed):
        await run_incremental(
            worker_engine, TENANT, source, opened(PagedConnector(source, kill_after=2))
        )
    (failed,) = _rows(migrated_url, RUNS, s=source)
    assert (failed["status"], failed["error"]) == ("failed", "Killed")
    assert [r["cursor_value"] for r in _rows(migrated_url, CURSOR, s=source)] == ["p3"]

    resumed = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(resumed))
    assert resumed.cursors == ["p3"]
    assert [r["status"] for r in _rows(migrated_url, RUNS, s=source)] == ["failed", "success"]
    assert len(_rows(migrated_url, RECORDS, s=source)) == PAGES


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_finished_run_clears_the_cursor_and_the_next_poll_starts_fresh(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert _rows(migrated_url, CURSOR, s=source) == []
    again = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(again))
    assert again.cursors == [None]
    assert len(_rows(migrated_url, RECORDS, s=source)) == PAGES  # the replay adds no duplicate


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_killed_run_is_closed_as_interrupted_by_the_next_run(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(
        migrated_url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type) VALUES (:t, :s, 'incremental')",
        t=TENANT,
        s=source,
    )
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    runs = _rows(migrated_url, RUNS, s=source)
    assert sorted((r["status"], r["error"] or "") for r in runs) == [
        ("failed", "Interrupted"),
        ("success", ""),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-008")
@pytest.mark.req("REQ-075")
async def test_req008_req075_scheduler_queues_incremental_only_after_a_finished_backfill(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    schedule = build_schedules(60)[0]
    _connector(migrated_url, source, backfilled=False)
    await enqueue_due(worker_engine, schedule)
    assert _rows(migrated_url, JOBS, s=source) == []  # no backfill yet

    _exec(migrated_url, BACKFILL_RUN, t=TENANT, s=source, st="failed")
    await enqueue_due(worker_engine, schedule)
    assert _rows(migrated_url, JOBS, s=source) == []  # a failed backfill is not finished

    _exec(migrated_url, BACKFILL_RUN, t=TENANT, s=source, st="success")
    _exec(
        migrated_url,
        "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
        " VALUES (:t, :s, 'backfill', '\"p2\"')",
        t=TENANT,
        s=source,
    )
    await enqueue_due(worker_engine, schedule)
    assert _rows(migrated_url, JOBS, s=source) == []  # a backfill with a resume cursor is open

    _exec(migrated_url, "DELETE FROM app.sync_cursor WHERE source = :s", s=source)
    await enqueue_due(worker_engine, schedule)
    keys = [r["dedupe_key"] for r in _rows(migrated_url, JOBS, s=source)]
    assert keys == [f"incremental:{source}"]


@pytest.mark.req("REQ-008")
@pytest.mark.req("REQ-075")
def test_req008_req075_poll_fires_every_configured_interval_on_a_frozen_clock() -> None:
    now = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    for minutes in (60, 15):
        schedule = build_schedules(minutes)[0]
        assert schedule.kind == INCREMENTAL
        first = schedule.trigger.get_next_fire_time(None, now)
        assert first is not None
        second = schedule.trigger.get_next_fire_time(first, first)
        assert second is not None
        assert second - first == timedelta(minutes=minutes)


@pytest.mark.integration
@pytest.mark.req("REQ-015")
async def test_req015_incremental_handler_opens_the_connector_and_writes_changes(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    opened: list[tuple[str, str]] = []

    @asynccontextmanager
    async def open_connector(tenant: str, name: str) -> AsyncIterator[PagedConnector]:
        opened.append((tenant, name))
        yield PagedConnector(source)

    handler = make_incremental_handler(worker_engine, open_connector)
    job = Job(None, TENANT, "high", INCREMENTAL, {"source": source}, 1, 5, "w")  # type: ignore[arg-type]

    async def run(session: AsyncSession) -> None:
        await handler(session, job)

    await run_job(worker_engine, TENANT, run)
    assert opened == [(TENANT, source)]
    assert len(_rows(migrated_url, RECORDS, s=source)) == PAGES


@pytest.mark.req("REQ-075")
async def test_req075_first_incremental_tick_is_due_at_startup_not_one_interval_later(
    worker_engine: AsyncEngine,
) -> None:
    async def noop(_s: AsyncSession, _j: Job) -> None: ...

    scheduler = build_scheduler(worker_engine, {INCREMENTAL: noop})
    scheduler.start(paused=True)
    try:
        (job,) = scheduler.get_jobs()
        assert job.next_run_time is not None
        assert job.next_run_time - datetime.now(UTC) < timedelta(seconds=5)
    finally:
        scheduler.shutdown(wait=False)


RUN_AT = (
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, started_at, ended_at, error)"
    " VALUES (:t, :s, :jt, :st, :at, :at, CASE WHEN :st = 'failed' THEN 'Boom' END)"
)
T = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)


@pytest.mark.integration
@pytest.mark.req("REQ-075")
async def test_req075_since_is_the_last_success_start_minus_margin_and_a_failure_does_not_move_it(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    for job_type, status, at in (
        ("incremental", "success", T),
        ("incremental", "failed", T + timedelta(hours=1)),
        ("backfill", "failed", T + timedelta(hours=2)),
    ):
        _exec(migrated_url, RUN_AT, t=TENANT, s=source, jt=job_type, st=status, at=at)
    # Later successes of another tenant and of another source must not move the mark.
    _exec(
        migrated_url,
        RUN_AT,
        t=OTHER_TENANT,
        s=source,
        jt="incremental",
        st="success",
        at=T + timedelta(hours=3),
    )
    _exec(
        migrated_url,
        RUN_AT,
        t=TENANT,
        s="other-src",
        jt="incremental",
        st="success",
        at=T + timedelta(hours=3),
    )
    connector = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(connector))
    assert connector.sinces == [T - SYNC_SINCE_SAFETY_MARGIN]
    assert connector.sinces[0] is not None and connector.sinces[0].tzinfo is not None


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_first_incremental_after_a_backfill_starts_at_the_backfill_start(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    _exec(migrated_url, RUN_AT, t=TENANT, s=source, jt="backfill", st="success", at=T)
    connector = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(connector))
    assert connector.sinces == [T - timedelta(minutes=10)]


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_without_a_successful_run_since_is_none(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    connector = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(connector))
    assert connector.sinces == [None]


@pytest.mark.integration
@pytest.mark.req("REQ-075")
@pytest.mark.parametrize("job_type", ["incremental", "backfill"])
async def test_req075_success_that_resumed_after_a_failure_reaches_back_to_the_failed_start(
    worker_engine: AsyncEngine, migrated_url: str, source: str, job_type: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    rows = (
        (job_type, "success", T - timedelta(hours=5)),
        (job_type, "failed", T),
        (job_type, "success", T + timedelta(hours=1)),
    )
    for jt, status, at in rows:
        _exec(migrated_url, RUN_AT, t=TENANT, s=source, jt=jt, st=status, at=at)
    connector = PagedConnector(source)
    await run_incremental(worker_engine, TENANT, source, opened(connector))
    assert connector.sinces == [T - SYNC_SINCE_SAFETY_MARGIN]


class _NoPage(PagedConnector):
    """A connector that ends its iteration without any page."""

    async def incremental(
        self, cursor: str | None, since: datetime | None
    ) -> AsyncIterator[SyncPage]:
        self.cursors.append(cursor)
        return
        yield


def _stale_cursor(url: str, source: str) -> None:
    _exec(
        url,
        "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
        " VALUES (:t, :s, 'incremental', CAST(:v AS jsonb))",
        t=TENANT,
        s=source,
        v='"p3"',
    )


def _count_finish(monkeypatch: pytest.MonkeyPatch, error: Exception | None = None) -> list[str]:
    calls: list[str] = []

    async def fake(session: AsyncSession, tenant_id: str, source: str) -> None:
        calls.append(source)
        if error:
            raise error

    monkeypatch.setattr(hooks, "finish_run", fake)
    return calls


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_run_without_a_final_page_clears_the_cursor_and_finishes_once(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)
    _stale_cursor(migrated_url, source)
    calls = _count_finish(monkeypatch)
    connector = _NoPage(source)
    await run_incremental(worker_engine, TENANT, source, opened(connector))
    assert connector.cursors == ["p3"]
    assert _rows(migrated_url, CURSOR, s=source) == []
    assert calls == [source]
    assert [r["status"] for r in _rows(migrated_url, RUNS, s=source)] == ["success"]


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_run_with_a_final_page_finishes_exactly_once(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)
    calls = _count_finish(monkeypatch)
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert calls == [source]


@pytest.mark.integration
@pytest.mark.req("REQ-008")
async def test_req008_failing_finish_keeps_the_cursor_and_fails_the_run(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)
    _stale_cursor(migrated_url, source)
    _count_finish(monkeypatch, Killed("finish"))
    with pytest.raises(Killed):
        await run_incremental(worker_engine, TENANT, source, opened(_NoPage(source)))
    assert [r["cursor_value"] for r in _rows(migrated_url, CURSOR, s=source)] == ["p3"]
    assert [r["status"] for r in _rows(migrated_url, RUNS, s=source)] == ["failed"]


SEEDS = "SELECT tenant_id FROM app.job WHERE kind = 'dashboards.seed' ORDER BY 1"
ADD_SEED = (
    "INSERT INTO app.job (tenant_id, lane, kind, status, finished_at)"
    " VALUES (:t, 'low', 'dashboards.seed', :st, now())"
)


@pytest.mark.integration
@pytest.mark.req("REQ-094")
async def test_req094_incremental_success_queues_one_seed_job_and_the_next_success_none(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert [r["tenant_id"] for r in _rows(migrated_url, SEEDS)] == [TENANT]
    _exec(
        migrated_url,
        "UPDATE app.job SET status = 'done', finished_at = now() WHERE kind = 'dashboards.seed'",
    )
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert len(_rows(migrated_url, SEEDS)) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-094")
@pytest.mark.parametrize("state", ["done", "failed"])
async def test_req094_tenant_with_a_seed_job_in_any_state_gets_none(
    worker_engine: AsyncEngine, migrated_url: str, source: str, state: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, ADD_SEED, t=TENANT, st=state)
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert len(_rows(migrated_url, SEEDS)) == 1


@pytest.mark.integration
@pytest.mark.req("REQ-094")
async def test_req094_seed_job_of_another_tenant_does_not_stop_the_seed_of_this_tenant(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, ADD_SEED, t=OTHER_TENANT, st="done")
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert sorted(r["tenant_id"] for r in _rows(migrated_url, SEEDS)) == sorted(
        [OTHER_TENANT, TENANT]
    )


APP_SEEDS = (
    "SELECT tenant_id, payload->>'source' AS source FROM app.job"
    " WHERE kind = 'dashboards.seed_app' ORDER BY 1, 2"
)


@pytest.mark.integration
@pytest.mark.req("REQ-094")
async def test_req094_incremental_success_queues_the_app_dashboard_job_once_for_its_app(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)
    # A source without a dashboard of its own gets no job.
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert _rows(migrated_url, APP_SEEDS) == []
    monkeypatch.setattr("aiad.dashboards.seed_job.APP_DASHBOARDS", {source: "asana.json"})
    for _ in range(2):
        await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert [tuple(r.values()) for r in _rows(migrated_url, APP_SEEDS)] == [(TENANT, source)]


@pytest.mark.integration
@pytest.mark.req("REQ-094")
async def test_req094_failed_incremental_run_queues_no_seed_job(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)
    # The source has a dashboard of its own, so a job for it would be queued after a success.
    monkeypatch.setattr("aiad.dashboards.seed_job.APP_DASHBOARDS", {source: "asana.json"})
    with pytest.raises(Killed):
        await run_incremental(
            worker_engine, TENANT, source, opened(PagedConnector(source, kill_after=2))
        )
    assert _rows(migrated_url, SEEDS) == []
    assert _rows(migrated_url, APP_SEEDS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-094")
async def test_req094_failed_seed_enqueue_does_not_fail_the_sync(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector(migrated_url, source)

    async def boom(session: AsyncSession, tenant_id: str) -> bool:
        raise RuntimeError("queue down")

    monkeypatch.setattr("aiad.sync.incremental.queue_seed_once", boom)
    await run_incremental(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert [r["status"] for r in _rows(migrated_url, RUNS, s=source)] == ["success"]
