"""The dashboard of an app is created by a job after the first sync of that app (AIAD-535).

`test_prebuilt_dashboards.py` covers the grants and the tenant scope of the function (REQ-052).
"""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from admin.test_credentials import A, B, _app, _client, _stored
from admin.test_prebuilt_dashboards import (  # noqa: F401
    STATE,
    _dashboards,
    _ensure,
    _exec,
    _users,
    worker,
)
from aiad.dashboards.prebuilt import APP_DASHBOARDS, ensure_app_dashboard
from aiad.dashboards.seed_job import APP_KIND, handle_app_seed, queue_app_seed_once
from aiad.sync.backfill import run_backfill
from aiad.sync.queue import Job
from aiad.tenancy.worker import run_job
from sync.conftest import opened
from sync.test_backfill import Killed, PagedConnector

APP_JOBS = (
    "SELECT tenant_id, payload->>'source', status FROM app.job"  # noqa: S608
    f" WHERE kind = '{APP_KIND}' ORDER BY tenant_id, 2"
)

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-094")]


@pytest.fixture(autouse=True)
def _clean_app_jobs(migrated_url: str) -> Iterator[None]:
    yield
    _exec(migrated_url, "DELETE FROM app.job WHERE kind = :k", k=APP_KIND)


def _job(tenant: str, payload: dict[str, Any]) -> Job:
    return Job(None, tenant, "low", APP_KIND, payload, 1, 5, "w")  # type: ignore[arg-type]


async def _handle(engine: AsyncEngine, tenant: str, payload: dict[str, Any]) -> None:
    async def run(session: AsyncSession) -> None:
        await handle_app_seed(session, _job(tenant, payload))

    await run_job(engine, tenant, run)


async def _queue(engine: AsyncEngine, tenant: str, source: str) -> bool:
    async def run(session: AsyncSession) -> bool:
        return await queue_app_seed_once(session, tenant, source)

    return await run_job(engine, tenant, run)


async def test_req094_job_creates_the_dashboard_of_its_app_for_management_only(
    worker: AsyncEngine,  # noqa: F811
    migrated_url: str,
) -> None:
    await _handle(worker, A, {"source": "asana"})
    first = _dashboards(migrated_url, A)
    # Four widgets, shared with seed-m1 and seed-m2 and not with the Admin.
    assert [(r[0], r[2], r[3]) for r in first] == [("Asana", 4, 2)]
    assert _dashboards(migrated_url, B) == []
    # A second job makes no copy and keeps the widgets.
    await _handle(worker, A, {"source": "asana"})
    assert _dashboards(migrated_url, A) == first


async def test_req094_each_app_has_a_dashboard_that_the_function_accepts(
    worker: AsyncEngine,  # noqa: F811
    migrated_url: str,
) -> None:
    async def all_apps(session: AsyncSession) -> list[bool]:
        return [await ensure_app_dashboard(session, source) for source in APP_DASHBOARDS]

    assert await run_job(worker, A, all_apps) == [True] * 5
    rows = _dashboards(migrated_url, A)
    assert [r[0] for r in rows] == ["Asana", "HubSpot", "Jira", "MOCO", "Notion"]
    assert all(r[2] > 0 and r[3] == 2 for r in rows)


@pytest.mark.parametrize("payload", [{}, {"source": "unknown"}, {"source": None}])
async def test_req094_job_without_a_known_app_fails_and_creates_nothing(
    worker: AsyncEngine,  # noqa: F811
    migrated_url: str,
    payload: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="no app with a dashboard"):
        await _handle(worker, A, payload)
    assert _dashboards(migrated_url, A) == []


async def test_req094_app_dashboard_alone_does_not_make_the_standard_dashboards_created(
    app_engine: AsyncEngine,
    worker: AsyncEngine,  # noqa: F811
) -> None:
    await _handle(worker, A, {"source": "moco"})
    async with _client(_app(app_engine, A)) as client:
        assert (await client.get(STATE)).json() == {"state": "none"}
        await _ensure(worker, A)
        assert (await client.get(STATE)).json() == {"state": "created"}


async def test_req094_job_is_queued_once_for_each_tenant_and_app_in_any_state(
    worker: AsyncEngine,  # noqa: F811
    migrated_url: str,
) -> None:
    assert await _queue(worker, A, "asana") is True
    assert await _queue(worker, A, "asana") is False
    for state in ("done", "failed"):
        _exec(
            migrated_url,
            "UPDATE app.job SET status = :s, finished_at = now() WHERE kind = :k",
            s=state,
            k=APP_KIND,
        )
        assert await _queue(worker, A, "asana") is False
    # Another app and another tenant have their own job.
    assert await _queue(worker, A, "jira") is True
    assert await _queue(worker, B, "asana") is True
    assert await _queue(worker, A, "upload") is False
    assert [r[:2] for r in _stored(migrated_url, APP_JOBS)] == [
        (A, "asana"),
        (A, "jira"),
        (B, "asana"),
    ]


async def test_req094_backfill_end_queues_the_job_of_its_app_and_a_failed_one_none(
    worker: AsyncEngine,  # noqa: F811
    migrated_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("aiad.dashboards.seed_job.APP_DASHBOARDS", {"seed-src": "asana.json"})
    _exec(
        migrated_url, "INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'seed-src')", t=A
    )
    try:
        with pytest.raises(Killed):
            await run_backfill(
                worker, A, "seed-src", opened(PagedConnector("seed-src", kill_after=1))
            )
        assert _stored(migrated_url, APP_JOBS) == []
        for _ in range(2):
            await run_backfill(worker, A, "seed-src", opened(PagedConnector("seed-src")))
        assert _stored(migrated_url, APP_JOBS) == [(A, "seed-src", "queued")]
    finally:
        for table in ("raw.record", "app.sync_run", "app.sync_cursor", "app.connector"):
            _exec(migrated_url, f"DELETE FROM {table} WHERE source = 'seed-src'")  # noqa: S608
