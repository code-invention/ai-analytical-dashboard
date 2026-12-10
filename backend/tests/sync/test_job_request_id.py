import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest
import structlog
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.logging import bind_request_id, configure_logging, get_request_id
from aiad.sync.queue import claim, enqueue
from aiad.sync.worker import ALL_LANES, process
from aiad.tenancy.context import TenantContext, tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import TENANT, role_url

pytestmark = pytest.mark.integration
LEASE = timedelta(minutes=5)
RID_A = "req-a.synthetic-1"
RID_B = "req-b.synthetic-2"


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.job"))
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=8)
    yield engine
    await engine.dispose()


@pytest.fixture(autouse=True)
def clean_context() -> Iterator[None]:
    structlog.contextvars.clear_contextvars()
    yield
    structlog.contextvars.clear_contextvars()


async def enqueue_with(worker: AsyncEngine, request_id: str | None, kind: str = "k") -> None:
    if request_id:
        bind_request_id(request_id)
    async with tenant_session(worker, TenantContext(TENANT, "worker", ("worker",))) as session:
        assert await enqueue(session, TENANT, kind, "high")
    structlog.contextvars.clear_contextvars()


def stored(owner: Engine) -> list[str | None]:
    with owner.connect() as conn:
        return [r[0] for r in conn.execute(text("SELECT request_id FROM app.job ORDER BY id"))]


def log_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


@pytest.mark.req("REQ-070")
async def test_req070_enqueue_stores_the_current_request_id(
    owner: Engine, worker: AsyncEngine
) -> None:
    await enqueue_with(worker, RID_A)
    assert stored(owner) == [RID_A]


@pytest.mark.req("REQ-070")
async def test_req070_enqueue_without_request_id_or_with_unsafe_one_stores_null(
    owner: Engine, worker: AsyncEngine
) -> None:
    await enqueue_with(worker, None, "a")
    await enqueue_with(worker, "jane doe@example.test", "b")
    assert stored(owner) == [None, None]


@pytest.mark.req("REQ-070")
async def test_req070_database_rejects_an_unsafe_request_id(owner: Engine) -> None:
    with pytest.raises(DBAPIError), owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.job (tenant_id, lane, kind, request_id)"
                " VALUES (:t, 'high', 'k', 'bad id')"
            ),
            {"t": TENANT},
        )


@pytest.mark.req("REQ-070")
async def test_req070_every_log_line_of_a_job_carries_the_request_id_of_its_request(
    owner: Engine, worker: AsyncEngine, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("INFO")
    await enqueue_with(worker, RID_A)

    async def handler(_s: AsyncSession, _j: Any) -> None:
        structlog.get_logger().info("job_step")
        raise RuntimeError("synthetic failure")

    job = await claim(worker, "w1", ALL_LANES, LEASE)
    assert job is not None
    capsys.readouterr()
    await process(worker, {"k": handler}, job)
    lines = log_lines(capsys)
    assert {line["event"] for line in lines} >= {"job_step", "job_failed"}
    assert {line["request_id"] for line in lines} == {RID_A}
    assert get_request_id() is None  # the binding is removed after the job


@pytest.mark.req("REQ-070")
async def test_req070_job_without_stored_request_id_gets_one_shared_by_its_lines(
    owner: Engine, worker: AsyncEngine, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("INFO")
    await enqueue_with(worker, None)
    seen: list[str | None] = []

    async def handler(_s: AsyncSession, _j: Any) -> None:
        seen.append(get_request_id())
        structlog.get_logger().info("job_step")
        raise RuntimeError("synthetic failure")

    job = await claim(worker, "w1", ALL_LANES, LEASE)
    assert job is not None
    capsys.readouterr()
    await process(worker, {"k": handler}, job)
    ids = {line["request_id"] for line in log_lines(capsys)}
    assert len(ids) == 1
    assert seen[0] in ids
    assert seen[0] not in (None, RID_A)


@pytest.mark.req("REQ-070")
async def test_req070_concurrent_jobs_log_only_their_own_request_id(
    owner: Engine, worker: AsyncEngine, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("INFO")
    await enqueue_with(worker, RID_A, "a")
    await enqueue_with(worker, RID_B, "b")
    barrier = asyncio.Barrier(2)

    def make(kind: str) -> Any:
        async def handler(_s: AsyncSession, _j: Any) -> None:
            await barrier.wait()  # both jobs run at the same time
            structlog.get_logger().info(f"step_{kind}")
            raise RuntimeError("synthetic failure")

        return handler

    jobs = [await claim(worker, f"w{n}", ALL_LANES, LEASE) for n in range(2)]
    assert all(jobs)
    capsys.readouterr()
    registry = {"a": make("a"), "b": make("b")}
    async with asyncio.TaskGroup() as group:
        for job in jobs:
            assert job is not None
            group.create_task(process(worker, registry, job))
    by_event = {line["event"]: line["request_id"] for line in log_lines(capsys)}
    assert by_event["step_a"] == RID_A
    assert by_event["step_b"] == RID_B


@pytest.mark.req("REQ-077")
def test_req077_worker_entrypoint_logs_json_and_drops_forbidden_fields(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import aiad.worker as entry

    calls: list[str] = []

    def record_and_configure(level: str) -> None:
        calls.append(level)
        configure_logging(level)

    monkeypatch.setattr(entry, "configure_logging", record_and_configure)
    monkeypatch.setattr(
        entry,
        "get_settings",
        lambda: SimpleNamespace(
            log_level="INFO",
            smtp_host="",
            smtp_port=None,
            smtp_user="",
            smtp_password=SecretStr(""),
            alert_email_to="",
            alert_email_from="",
        ),
    )
    monkeypatch.setattr(entry, "create_worker_engine", _stop_at_engine)
    with pytest.raises(_StopError):
        asyncio.run(entry.main())
    assert calls == ["INFO"]
    structlog.get_logger().info("worker_started", email="jane.doe@example.test")
    (line,) = [x for x in log_lines(capsys) if x["event"] == "worker_started"]
    assert "email" not in line
    assert "jane.doe" not in json.dumps(line)


class _StopError(Exception):
    pass


def _stop_at_engine(_settings: Any) -> Any:
    raise _StopError
