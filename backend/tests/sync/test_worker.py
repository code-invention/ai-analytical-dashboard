import asyncio
import importlib
import time
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import structlog.testing
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.sync.queue import Job, Lane, claim, enqueue
from aiad.sync.scheduler import INCREMENTAL, SCHEDULES, build_scheduler, enqueue_due
from aiad.sync.worker import ALL_LANES, process, run_worker
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url

pytestmark = pytest.mark.integration
LEASE = timedelta(minutes=5)
SOURCE = "queue-test-source"
REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine: seeds rows with controlled values and removes them afterwards."""
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.job"))
        conn.execute(text("DELETE FROM app.sync_run WHERE source = :s"), {"s": SOURCE})
        conn.execute(text("DELETE FROM app.connector WHERE source = :s"), {"s": SOURCE})
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=8)
    yield engine
    await engine.dispose()


def seed(owner: Engine, tenant: str, lane: Lane, kind: str = "k", **cols: Any) -> None:
    columns = {"tenant_id": tenant, "lane": lane, "kind": kind, **cols}
    names = ", ".join(columns)
    marks = ", ".join(f":{c}" for c in columns)
    with owner.begin() as conn:
        conn.execute(text(f"INSERT INTO app.job ({names}) VALUES ({marks})"), columns)  # noqa: S608


def finish_backfill(owner: Engine, *tenants: str) -> None:
    with owner.begin() as conn:
        for tenant in tenants:
            conn.execute(
                text(
                    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at)"
                    " VALUES (:t, :s, 'backfill', 'success', now())"
                ),
                {"t": tenant, "s": SOURCE},
            )


def rows(owner: Engine, **where: str) -> list[Any]:
    clause = " AND ".join(f"{c} = :{c}" for c in where) or "true"
    with owner.connect() as conn:
        sql = f"SELECT * FROM app.job WHERE {clause} ORDER BY created_at, id"  # noqa: S608
        return list(conn.execute(text(sql), where).mappings())


async def take(worker: AsyncEngine, name: str = "w1") -> Job:
    job = await claim(worker, name, ALL_LANES, LEASE)
    assert job is not None
    return job


@pytest.mark.req("REQ-012")
async def test_req012_high_only_slot_runs_an_incremental_while_a_backfill_fills_the_low_lane(
    owner: Engine, worker: AsyncEngine
) -> None:
    release, both_busy, incremental_ran = asyncio.Event(), asyncio.Event(), asyncio.Event()
    ran: list[str] = []

    async def block(_s: AsyncSession, job: Job) -> None:
        ran.append(job.kind)
        if len(ran) == 2:
            both_busy.set()
        await release.wait()

    async def quick(_s: AsyncSession, job: Job) -> None:
        ran.append(job.kind)
        incremental_ran.set()

    for _ in range(3):
        seed(owner, TENANT, "low", "backfill")
    poll = 0.2
    stop = asyncio.Event()
    task = asyncio.create_task(
        run_worker(
            worker,
            {"backfill": block, "incremental": quick},
            concurrency=3,
            poll_interval=poll,
            lease=LEASE,
            stop=stop,
        )
    )
    try:
        async with asyncio.timeout(5):
            await both_busy.wait()  # both low slots are busy; one backfill waits
            context = TenantContext(TENANT, "worker", ("worker",))
            queued_at = time.monotonic()
            async with tenant_session(worker, context) as session:
                await enqueue(session, TENANT, "incremental", "high")
            await incremental_ran.wait()
            waited = time.monotonic() - queued_at
    finally:
        release.set()
        stop.set()
        await task
    assert ran.count("incremental") == 1
    assert waited < 2 * poll + 0.3  # about two poll intervals, plus scheduling slack


@pytest.mark.req("REQ-012")
async def test_req012_failed_job_is_retried_with_backoff_until_attempts_are_used(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high", max_attempts=2)

    async def boom(_s: AsyncSession, _j: Job) -> None:
        raise RuntimeError("record content must not be stored")

    await process(worker, {"k": boom}, await take(worker))
    (row,) = rows(owner)
    assert (row["status"], row["attempts"], row["last_error"]) == ("queued", 1, "RuntimeError")
    assert row["locked_until"] is None
    assert row["run_after"] > row["started_at"] + timedelta(seconds=25)
    assert await claim(worker, "w1", ALL_LANES, LEASE) is None  # waits for the backoff
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.job SET run_after = now()"))
    await process(worker, {"k": boom}, await take(worker))
    (row,) = rows(owner)
    assert (row["status"], row["attempts"], row["finished_at"] is not None) == ("failed", 2, True)


@pytest.mark.req("REQ-012")
async def test_req012_job_runs_in_its_tenant_context_and_is_marked_done(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, OTHER_TENANT, "high")
    seen: list[Any] = []

    async def handler(session: AsyncSession, _j: Job) -> None:
        row = await session.execute(
            text("SELECT current_setting('app.tenant_id'), current_setting('app.roles')")
        )
        seen.append(tuple(row.one()))

    await process(worker, {"k": handler}, await take(worker))
    assert seen == [(OTHER_TENANT, "worker")]
    assert rows(owner)[0]["status"] == "done"


@pytest.mark.req("REQ-012")
async def test_req012_unknown_kind_fails_without_retry(owner: Engine, worker: AsyncEngine) -> None:
    seed(owner, TENANT, "high", "nobody-handles-this")
    await process(worker, {}, await take(worker))
    (row,) = rows(owner)
    assert (row["status"], row["last_error"]) == ("failed", "UnknownJobKind")


@pytest.mark.req("REQ-012")
async def test_req012_long_job_keeps_its_lease_and_is_not_claimed_by_a_second_slot(
    owner: Engine, worker: AsyncEngine
) -> None:
    lease = timedelta(seconds=0.6)
    seed(owner, TENANT, "high")
    started = asyncio.Event()

    async def slow(_s: AsyncSession, _j: Job) -> None:
        started.set()
        await asyncio.sleep(1.8)  # three times the lease

    job = await claim(worker, "w1", ALL_LANES, lease)
    assert job is not None
    task = asyncio.create_task(process(worker, {"k": slow}, job, lease))
    await started.wait()
    for _ in range(4):
        await asyncio.sleep(0.4)
        assert await claim(worker, "w2", ALL_LANES, lease) is None
    await task
    (row,) = rows(owner)
    assert (row["status"], row["attempts"]) == ("done", 1)


@pytest.mark.req("REQ-008")
async def test_req008_scheduler_enqueues_hourly_incremental_per_enabled_connector_once(
    owner: Engine, worker: AsyncEngine
) -> None:
    with owner.begin() as conn:
        for tenant, enabled in ((TENANT, True), (OTHER_TENANT, True), ("eval", False)):
            conn.execute(
                text(
                    "INSERT INTO app.connector (tenant_id, source, enabled)"
                    " VALUES (:t, :s, :e) ON CONFLICT DO NOTHING"
                ),
                {"t": tenant, "s": SOURCE, "e": enabled},
            )
    finish_backfill(owner, TENANT, OTHER_TENANT, "eval")
    incremental = next(s for s in SCHEDULES if s.kind == INCREMENTAL)
    # ew-tec is onboarding: its connector is enabled here, so it is served; eval has none enabled.
    assert await enqueue_due(worker, incremental) == 2
    assert await enqueue_due(worker, incremental) == 0
    found = rows(owner, kind=INCREMENTAL)
    assert {(r["tenant_id"], r["lane"], r["dedupe_key"]) for r in found} == {
        (TENANT, "high", f"incremental:{SOURCE}"),
        (OTHER_TENANT, "high", f"incremental:{SOURCE}"),
    }


@pytest.mark.req("REQ-012")
async def test_req012_lost_lease_stops_the_job_and_records_nothing(
    owner: Engine, worker: AsyncEngine
) -> None:
    lease = timedelta(seconds=0.6)
    seed(owner, TENANT, "high")
    started, finished = asyncio.Event(), asyncio.Event()

    async def slow(_s: AsyncSession, _j: Job) -> None:
        started.set()
        try:
            await asyncio.sleep(5)
        finally:
            finished.set()

    job = await claim(worker, "w1", ALL_LANES, lease)
    assert job is not None
    task = asyncio.create_task(process(worker, {"k": slow}, job, lease))
    await started.wait()
    with owner.begin() as conn:  # another worker took the job over
        conn.execute(text("UPDATE app.job SET attempts = attempts + 1, locked_by = 'w2'"))
    async with asyncio.timeout(3):
        await task
    assert finished.is_set()  # the handler was cancelled
    (row,) = rows(owner)
    assert (row["status"], row["locked_by"], row["attempts"]) == ("running", "w2", 2)


@pytest.mark.req("REQ-012")
async def test_req012_stop_cancels_the_handler_and_requeues_the_job_at_once(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high")
    started, cancelled, stop = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def slow(_s: AsyncSession, _j: Job) -> None:
        started.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    task = asyncio.create_task(process(worker, {"k": slow}, await take(worker), LEASE, stop))
    await started.wait()
    stop.set()
    async with asyncio.timeout(3):
        await task
    assert cancelled.is_set()
    (row,) = rows(owner)
    assert (row["status"], row["last_error"], row["locked_by"], row["locked_until"]) == (
        "queued",
        "WorkerStopped",
        None,
        None,
    )


@pytest.mark.req("REQ-008")
async def test_req008_one_failing_tenant_does_not_stop_the_others(
    owner: Engine, worker: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    with owner.begin() as conn:
        for tenant in (TENANT, OTHER_TENANT):
            conn.execute(
                text(
                    "INSERT INTO app.connector (tenant_id, source, enabled) VALUES (:t, :s, true)"
                ),
                {"t": tenant, "s": SOURCE},
            )
    finish_backfill(owner, TENANT, OTHER_TENANT)
    real = run_job

    async def flaky(engine: AsyncEngine, tenant: str, job: Any) -> Any:
        if tenant == OTHER_TENANT:
            raise RuntimeError("tenant-secret-detail")
        return await real(engine, tenant, job)

    monkeypatch.setattr("aiad.sync.scheduler.run_job", flaky)
    incremental = next(s for s in SCHEDULES if s.kind == INCREMENTAL)
    with structlog.testing.capture_logs() as logs:
        assert await enqueue_due(worker, incremental) == 1
    failed = [e for e in logs if e["event"] == "schedule_tenant_failed"]
    assert [(e["tenant_id"], e["error_type"]) for e in failed] == [(OTHER_TENANT, "RuntimeError")]
    assert "tenant-secret-detail" not in str(logs)
    assert [r["tenant_id"] for r in rows(owner, kind=INCREMENTAL)] == [TENANT]


@pytest.mark.req("REQ-001")
async def test_req001_main_shuts_down_scheduler_and_disposes_both_engines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    class FakeEngine:
        def __init__(self, name: str = "dispose") -> None:
            self.name = name

        async def dispose(self) -> None:
            calls.append(self.name)

    jobs: list[dict[str, Any]] = []

    class FakeScheduler:
        def add_job(self, func: Any, trigger: Any, **kwargs: Any) -> None:
            jobs.append({"func": func, "trigger": trigger, **kwargs})

        def start(self) -> None:
            calls.append("start")

        def shutdown(self, wait: bool) -> None:
            calls.append(f"shutdown wait={wait}")

    async def fake_run_worker(*_a: Any, **_k: Any) -> None:
        calls.append("run")

    worker_module = importlib.import_module("aiad.worker")
    settings = SimpleNamespace(
        log_level="INFO",
        worker_concurrency=2,
        sync_poll_interval_minutes=60,
        audit_retention_days=365,
        chat_retention_days=200,
        smtp_host="",  # mail off (AIAD-209): the worker starts without alert settings
        smtp_port=None,
        smtp_user="",
        smtp_password=SecretStr(""),
        alert_email_to="",
        alert_email_from="",
        database_pool_size=1,
        database_url=lambda: "postgresql+psycopg://app@invalid/db",
    )
    registries: list[Any] = []
    monkeypatch.setattr(worker_module, "get_settings", lambda: settings)
    monkeypatch.setattr(worker_module, "configure_logging", lambda _level: None)
    monkeypatch.setattr(worker_module, "create_worker_engine", lambda _s: FakeEngine())
    monkeypatch.setattr(
        worker_module, "create_async_engine", lambda *_a, **_k: FakeEngine("dispose app")
    )

    def fake_registry(_e: Any, _s: Any, app_engine: Any = None) -> dict[str, Any]:
        registries.append(app_engine)
        return {}

    monkeypatch.setattr(worker_module, "build_registry", fake_registry)
    monkeypatch.setattr(worker_module, "build_scheduler", lambda _e, _r, _s: FakeScheduler())
    monkeypatch.setattr(worker_module, "run_worker", fake_run_worker)
    await worker_module.main()
    assert calls == ["start", "run", "shutdown wait=False", "dispose app", "dispose"]
    assert registries[0].name == "dispose app"  # the aiad_app engine reaches the registry
    # AIAD-196: the upload cleanup is queued daily at 03:00 Europe/Berlin
    cleanup, retention, report = jobs
    # AIAD-517: the account report is due each 6 hours, with a jitter and no fixed time of day
    assert (report["func"], report["id"]) == (worker_module.enqueue_reports, "jira.report_accounts")
    assert report["trigger"].interval == timedelta(hours=6)
    assert report["trigger"].jitter == 1800
    assert cleanup["id"] == "uploads.cleanup"
    assert cleanup["func"].__name__ == "enqueue_cleanup"
    trigger = str(cleanup["trigger"])
    assert "hour='3'" in trigger
    assert "minute='0'" in trigger
    assert str(cleanup["trigger"].timezone) == "Europe/Berlin"
    # AIAD-208: the retention job runs daily at 03:30 with both limits from the settings
    assert retention["id"] == "retention.daily"
    assert retention["func"].__name__ == "run_retention"
    assert retention["args"][1:] == (365, 200)
    assert "hour='3'" in str(retention["trigger"])
    assert "minute='30'" in str(retention["trigger"])
    assert str(retention["trigger"].timezone) == "Europe/Berlin"
    assert retention["misfire_grace_time"] == 3600


@pytest.mark.req("REQ-012")
async def test_req012_dropped_complete_and_fail_are_logged_without_payload(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high", payload='{"secret": "record-content"}')
    seed(owner, TENANT, "high")
    done_job, failed_job = await take(worker, "w1"), await take(worker, "w2")
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.job SET attempts = attempts + 1"))  # both claims are stale

    async def ok(_s: AsyncSession, _j: Job) -> None: ...

    async def boom(_s: AsyncSession, _j: Job) -> None:
        raise RuntimeError("x")

    with structlog.testing.capture_logs() as logs:
        await process(worker, {"k": ok}, done_job)
        await process(worker, {"k": boom}, failed_job)
    events = {entry["event"]: entry for entry in logs}
    assert {"job_complete_dropped", "job_fail_dropped"} <= events.keys()
    assert "record-content" not in str(logs)
    assert {row["status"] for row in rows(owner)} == {"running"}


@pytest.mark.req("REQ-008")
async def test_req008_scheduler_schedules_only_kinds_with_a_handler(worker: AsyncEngine) -> None:
    async def noop(_s: AsyncSession, _j: Job) -> None: ...

    scheduler = build_scheduler(worker, {INCREMENTAL: noop})
    assert [j.id for j in scheduler.get_jobs()] == [INCREMENTAL]
    assert build_scheduler(worker, {}).get_jobs() == []
    assert str(scheduler.get_jobs()[0].trigger) == "interval[1:00:00]"


@pytest.mark.req("REQ-012")
async def test_req012_worker_needs_a_high_only_slot_and_a_second_slot(worker: AsyncEngine) -> None:
    with pytest.raises(ValueError, match="at least 2"):
        await run_worker(
            worker, {}, concurrency=1, poll_interval=0.1, lease=LEASE, stop=asyncio.Event()
        )


@pytest.mark.req("REQ-001")
def test_req001_worker_entry_point_is_aiad_worker_module() -> None:
    module = importlib.import_module("aiad.worker")
    assert asyncio.iscoroutinefunction(module.main)
    assert '"-m", "aiad.worker"' in (REPO / "deploy/compose.yaml").read_text()
