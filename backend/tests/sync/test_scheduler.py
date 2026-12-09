"""A paused source queues no job and a job queued before the pause does nothing (AIAD-381)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.backfill import BACKFILL, make_backfill_handler
from aiad.sync.connector_config import parse_config, source_paused
from aiad.sync.contract import Connector
from aiad.sync.incremental import make_incremental_handler
from aiad.sync.queue import Job
from aiad.sync.reconcile import make_reconcile_handler
from aiad.sync.scheduler import INCREMENTAL, RECONCILE, build_schedules, enqueue_due
from aiad.tenancy.worker import run_job
from sync.conftest import TENANT
from sync.test_incremental import _clean_jobs, _connector, _exec, _rows  # noqa: F401

ANY_JOB = "SELECT kind FROM app.job WHERE payload->>'source' = :s AND kind LIKE 'sync.%'"
RUNS = "SELECT 1 FROM app.sync_run WHERE source = :s"
PAUSE = "UPDATE app.connector SET config = '{\"paused\": true}' WHERE source = :s"


@pytest.mark.req("REQ-095")
def test_req095_parse_config_accepts_the_paused_key() -> None:
    assert parse_config("jira", {"projects": ["AIA"], "paused": True}).projects == ["AIA"]
    assert parse_config("notion", {"paused": True}).clientProperty == "Client"
    assert parse_config("moco", {"paused": True}).areas is not None


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_the_scheduler_queues_nothing_for_a_paused_source_until_it_resumes(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, PAUSE, s=source)
    for schedule in build_schedules(60):
        await enqueue_due(worker_engine, schedule)
    assert _rows(migrated_url, ANY_JOB, s=source) == []

    _exec(migrated_url, "UPDATE app.connector SET config = '{}' WHERE source = :s", s=source)
    for schedule in build_schedules(60):
        await enqueue_due(worker_engine, schedule)
    kinds = sorted(r["kind"] for r in _rows(migrated_url, ANY_JOB, s=source))
    assert kinds == [INCREMENTAL, RECONCILE]


@pytest.mark.integration
@pytest.mark.req("REQ-095")
async def test_req095_source_paused_reads_only_a_true_flag(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    async def paused(session: AsyncSession) -> bool:
        return await source_paused(session, source)

    assert await run_job(worker_engine, TENANT, paused) is False  # no connector row
    _connector(migrated_url, source)
    assert await run_job(worker_engine, TENANT, paused) is False
    _exec(migrated_url, PAUSE, s=source)
    assert await run_job(worker_engine, TENANT, paused) is True


@pytest.mark.integration
@pytest.mark.req("REQ-095")
@pytest.mark.parametrize("kind", [BACKFILL, INCREMENTAL, RECONCILE])
async def test_req095_a_job_queued_before_the_pause_ends_without_a_source_request(
    worker_engine: AsyncEngine, migrated_url: str, source: str, kind: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    _exec(migrated_url, PAUSE, s=source)
    opened: list[str] = []

    @asynccontextmanager
    async def open_connector(_tenant: str, name: str) -> AsyncIterator[Connector]:
        opened.append(name)
        raise AssertionError("a paused source must not open its connector")
        yield  # pragma: no cover

    handler = {
        BACKFILL: make_backfill_handler(worker_engine, open_connector),
        INCREMENTAL: make_incremental_handler(worker_engine, open_connector),
        RECONCILE: make_reconcile_handler(worker_engine, open_connector, 50),
    }[kind]
    job = Job(None, TENANT, "high", kind, {"source": source}, 1, 5, "w")  # type: ignore[arg-type]

    async def run(session: AsyncSession) -> None:
        await handler(session, job)

    await run_job(worker_engine, TENANT, run)
    assert opened == []
    assert _rows(migrated_url, RUNS, s=source) == []
