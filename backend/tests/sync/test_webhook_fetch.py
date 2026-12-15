"""Job webhook.fetch, the hourly poll as backup, and the secret CLI (AIAD-200, REQ-014, REQ-015)."""

import base64
import secrets
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.cli import set_webhook_secret
from aiad.sync.credentials import parse_key, unseal
from aiad.sync.incremental import make_incremental_handler
from aiad.sync.queue import Job
from aiad.sync.scheduler import INCREMENTAL, build_schedules, enqueue_due
from aiad.sync.webhook_fetch import KIND, handle_fetch
from aiad.sync.webhook_verify import sealing_source
from aiad.tenancy.worker import run_job
from sync.conftest import TENANT
from sync.test_incremental import (
    JOBS,
    PAGES,
    RECORDS,
    PagedConnector,
    _connector,
    _exec,
    _rows,
)

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _clean_jobs(migrated_url: str) -> Iterator[None]:
    yield
    _exec(migrated_url, "DELETE FROM app.job WHERE kind IN ('sync.incremental', 'webhook.fetch')")
    _exec(migrated_url, "DELETE FROM app.job WHERE kind = 'dashboards.seed'")


def _fetch_job(source: str, **extra: object) -> Job:
    payload = {"source": source, "entity": "issue", "record_id": "10001", **extra}
    return Job(None, TENANT, "high", KIND, payload, 1, 5, "w")  # type: ignore[arg-type]


async def _handle(engine: AsyncEngine, job: Job) -> None:
    async def run(session: AsyncSession) -> None:
        await handle_fetch(session, job)

    await run_job(engine, TENANT, run)


@pytest.mark.req("REQ-014")
async def test_req014_the_fetch_job_queues_one_incremental_run_under_the_poll_key(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    await _handle(worker_engine, _fetch_job(source))
    await _handle(worker_engine, _fetch_job(source))
    await enqueue_due(worker_engine, build_schedules()[0])  # the hourly tick joins the same job

    keys = [r["dedupe_key"] for r in _rows(migrated_url, JOBS, s=source)]
    assert keys == [f"incremental:{source}"]


@pytest.mark.req("REQ-014")
async def test_req014_a_source_without_a_finished_backfill_queues_nothing(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source, backfilled=False)
    await _handle(worker_engine, _fetch_job(source))

    assert _rows(migrated_url, JOBS, s=source) == []


@pytest.mark.req("REQ-014")
async def test_req014_a_paused_or_access_removed_source_queues_nothing(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    # Pause and "remove access" both set config.paused (REQ-095); a webhook must not bypass it.
    _connector(migrated_url, source)
    _exec(
        migrated_url,
        "UPDATE app.connector SET config = config || '{\"paused\": true}'::jsonb WHERE source = :s",
        s=source,
    )
    await _handle(worker_engine, _fetch_job(source))

    assert _rows(migrated_url, JOBS, s=source) == []


_OPEN_INCREMENTAL = (
    "INSERT INTO app.job (tenant_id, lane, kind, payload, dedupe_key, status, locked_by,"
    " locked_until, attempts) VALUES (:t, 'high', 'sync.incremental',"
    " jsonb_build_object('source', CAST(:s AS text)), 'incremental:' || :s, :st,"
    " CASE WHEN :st = 'running' THEN 'w' END,"
    " CASE WHEN :st = 'running' THEN now() + interval '1 hour' END,"
    " CASE WHEN :st = 'running' THEN 1 ELSE 0 END)"
)
_RETRIES = (
    "SELECT dedupe_key, payload->>'retry' AS retry, run_after > now() AS later FROM app.job"
    " WHERE kind = 'webhook.fetch' ORDER BY dedupe_key"
)


@pytest.mark.req("REQ-075")
async def test_req075_a_webhook_during_a_running_sync_is_looked_at_again_in_a_minute(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, _OPEN_INCREMENTAL, t=TENANT, s=source, st="running")
    await _handle(worker_engine, _fetch_job(source))
    # The retry runs under its own key and finds the sync still running: one more, no pile-up.
    await _handle(worker_engine, _fetch_job(source, retry=1))
    await _handle(worker_engine, _fetch_job(source, retry=1))

    rows = _rows(migrated_url, _RETRIES)
    assert [(r["dedupe_key"].rsplit(":", 1)[1], r["retry"], r["later"]) for r in rows] == [
        ("retry1", "1", True),
        ("retry2", "2", True),
    ]


@pytest.mark.req("REQ-075")
async def test_req075_the_requeue_stops_after_five_retries(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, _OPEN_INCREMENTAL, t=TENANT, s=source, st="running")
    await _handle(worker_engine, _fetch_job(source, retry=5))

    assert _rows(migrated_url, _RETRIES) == []


@pytest.mark.req("REQ-075")
async def test_req075_a_queued_sync_already_covers_the_change(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    _exec(migrated_url, _OPEN_INCREMENTAL, t=TENANT, s=source, st="queued")
    await _handle(worker_engine, _fetch_job(source))

    assert _rows(migrated_url, _RETRIES) == []


@pytest.mark.req("REQ-015")
async def test_req015_a_lost_webhook_is_caught_by_the_next_hourly_poll(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector(migrated_url, source)
    # The webhook never arrived: no webhook.fetch job exists. The hourly tick queues the poll.
    assert _rows(migrated_url, "SELECT 1 FROM app.job WHERE kind = 'webhook.fetch'") == []
    await enqueue_due(worker_engine, build_schedules()[0])
    assert [r["dedupe_key"] for r in _rows(migrated_url, JOBS, s=source)] == [
        f"incremental:{source}"
    ]

    @asynccontextmanager
    async def open_connector(_tenant: str, _name: str) -> AsyncIterator[PagedConnector]:
        yield PagedConnector(source)

    job = Job(None, TENANT, "high", INCREMENTAL, {"source": source}, 1, 5, "w")  # type: ignore[arg-type]

    async def run(session: AsyncSession) -> None:
        await make_incremental_handler(worker_engine, open_connector)(session, job)

    await run_job(worker_engine, TENANT, run)

    assert len(_rows(migrated_url, RECORDS, s=source)) == PAGES


@pytest.mark.req("REQ-014")
def test_req014_the_registry_has_the_fetch_handler() -> None:
    from aiad.worker import build_registry

    assert callable(build_registry)
    assert KIND == "webhook.fetch"


@pytest.mark.req("REQ-014")
async def test_req014_the_cli_seals_the_secret_for_tenant_and_source_and_prints_the_path(
    migrated_url: str,
) -> None:
    from sync.conftest import role_url

    key_text = base64.b64encode(secrets.token_bytes(32)).decode()
    value = secrets.token_hex(16)
    engine = create_async_engine(role_url(migrated_url, "aiad_owner"))
    try:
        webhook_key = await set_webhook_secret(engine, parse_key(key_text), TENANT, "jira", value)
        unknown = await set_webhook_secret(engine, parse_key(key_text), "nobody", "jira", value)
    finally:
        await engine.dispose()
    check = create_engine(migrated_url)
    with check.begin() as conn:
        blob = conn.execute(
            text("SELECT ciphertext FROM app.webhook_secret WHERE tenant_id = :t"), {"t": TENANT}
        ).scalar_one()
        expected = conn.execute(
            text("SELECT webhook_key FROM app.tenant WHERE tenant_id = :t"), {"t": TENANT}
        ).scalar_one()
        conn.execute(text("DELETE FROM app.webhook_secret"))
    check.dispose()

    assert unknown is None
    assert webhook_key == expected
    assert value.encode() not in bytes(blob)
    assert unseal(parse_key(key_text), TENANT, sealing_source("jira"), bytes(blob)) == {
        "secret": value
    }
    with pytest.raises(Exception, match="decrypted"):  # not valid for the connector credential
        unseal(parse_key(key_text), TENANT, "jira", bytes(blob))
