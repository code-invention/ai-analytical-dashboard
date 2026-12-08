"""The standard dashboards are created by a job after the first import (AIAD-377, REQ-094)."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from admin.test_credentials import A, B, _app, _client, _stored
from aiad.dashboards.prebuilt import ensure_prebuilt_dashboards
from aiad.dashboards.seed_job import KIND
from aiad.sync.backfill import run_backfill
from aiad.tenancy.worker import run_job
from sync.conftest import opened, role_url
from sync.test_backfill import Killed, PagedConnector

STATE = "/api/admin/prebuilt-dashboards"
RETRY = f"{STATE}/retry"
TITLES = ["Management Overview", "Capacity and Delivery"]
DASHBOARDS = (
    "SELECT d.title, d.id::text, count(DISTINCT w.id), count(DISTINCT s.user_id)"
    " FROM app.dashboard d JOIN app.user_account o ON o.user_id = d.owner_id"
    " LEFT JOIN app.widget w ON w.dashboard_id = d.id"
    " LEFT JOIN app.dashboard_share s ON s.dashboard_id = d.id"
    " WHERE d.tenant_id = :t AND o.entra_object_id = 'system:prebuilt-dashboards'"
    " GROUP BY d.title, d.id ORDER BY d.title"
)
JOBS = f"SELECT status FROM app.job WHERE kind = '{KIND}' ORDER BY created_at"  # noqa: S608

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-094")]


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _dashboards(url: str, tenant: str) -> list[tuple[Any, ...]]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = [tuple(r) for r in conn.execute(text(DASHBOARDS), {"t": tenant})]
    engine.dispose()
    return rows


@pytest.fixture(autouse=True)
def _users(migrated_url: str) -> Iterator[None]:
    """Two Management users and one Admin in tenant A, one Management user in tenant B."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for tenant, oid, roles in (
            (A, "seed-m1", "{management}"),
            (A, "seed-m2", "{management}"),
            (A, "seed-a1", "{admin}"),
            (B, "seed-m3", "{management}"),
        ):
            conn.execute(
                text(
                    "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name,"
                    " email, roles) VALUES (:t, :o, :o, 'x@example.invalid', CAST(:r AS text[]))"
                ),
                {"t": tenant, "o": oid, "r": roles},
            )
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.job WHERE kind = :k"), {"k": KIND})
        conn.execute(
            text(
                "DELETE FROM app.user_account WHERE entra_object_id LIKE 'seed-%'"
                " OR entra_object_id = 'system:prebuilt-dashboards'"
            )
        )
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=1)
    yield engine
    await engine.dispose()


async def _ensure(engine: AsyncEngine, tenant: str) -> list[str]:
    return await run_job(engine, tenant, ensure_prebuilt_dashboards)


async def test_req094_function_creates_both_dashboards_and_shares_with_management_only(
    worker: AsyncEngine, migrated_url: str
) -> None:
    assert await _ensure(worker, A) == TITLES
    rows = _dashboards(migrated_url, A)
    assert [r[0] for r in rows] == sorted(TITLES)
    assert all(r[2] > 0 for r in rows)
    assert {r[3] for r in rows} == {2}  # seed-m1 and seed-m2; not the Admin


async def test_req094_second_run_keeps_the_dashboard_ids_and_widgets_and_adds_no_copy(
    worker: AsyncEngine, migrated_url: str
) -> None:
    await _ensure(worker, A)
    first = _dashboards(migrated_url, A)
    assert await _ensure(worker, A) == []
    assert _dashboards(migrated_url, A) == first


async def test_req094_function_creates_only_the_missing_dashboard(
    worker: AsyncEngine, migrated_url: str
) -> None:
    await _ensure(worker, A)
    before = {r[0]: r for r in _dashboards(migrated_url, A)}
    _exec(migrated_url, "DELETE FROM app.dashboard WHERE title = 'Capacity and Delivery'")
    assert await _ensure(worker, A) == ["Capacity and Delivery"]
    after = {r[0]: r for r in _dashboards(migrated_url, A)}
    assert after["Management Overview"] == before["Management Overview"]
    assert after["Capacity and Delivery"][1] != before["Capacity and Delivery"][1]


async def test_req052_function_acts_on_the_session_tenant_only(
    worker: AsyncEngine, migrated_url: str
) -> None:
    await _ensure(worker, A)
    assert _dashboards(migrated_url, B) == []
    await _ensure(worker, B)
    assert {r[3] for r in _dashboards(migrated_url, B)} == {1}


async def test_req052_function_needs_a_tenant_and_the_worker_role(
    worker: AsyncEngine, migrated_url: str
) -> None:
    async def call(session: AsyncSession) -> None:
        await session.execute(text("SELECT set_config('app.roles', 'management', true)"))
        await session.scalar(text("SELECT app.ensure_prebuilt_dashboard('X', '[]'::jsonb)"))

    with pytest.raises(DBAPIError, match="role worker"):
        await run_job(worker, A, call)
    assert _dashboards(migrated_url, A) == []


async def test_req052_aiad_app_cannot_call_the_function(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="permission denied"):
            await conn.scalar(text("SELECT app.ensure_prebuilt_dashboard('X', '[]'::jsonb)"))


async def test_req094_backfill_end_queues_one_seed_job(
    worker: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _exec(
        migrated_url, "INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'seed-src')", t=A
    )
    try:
        for _ in range(2):
            await run_backfill(worker, A, "seed-src", opened(PagedConnector("seed-src")))
        assert _stored(migrated_url, JOBS) == [("queued",)]  # the second run deduped
    finally:
        for table in ("raw.record", "app.sync_run", "app.sync_cursor", "app.connector"):
            _exec(migrated_url, f"DELETE FROM {table} WHERE source = 'seed-src'")  # noqa: S608


async def test_req094_failed_backfill_queues_no_seed_job(
    worker: AsyncEngine, migrated_url: str
) -> None:
    _exec(
        migrated_url, "INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'seed-src')", t=A
    )
    try:
        with pytest.raises(Killed):
            await run_backfill(
                worker, A, "seed-src", opened(PagedConnector("seed-src", kill_after=1))
            )
        assert _stored(migrated_url, JOBS) == []
    finally:
        for table in ("raw.record", "app.sync_run", "app.sync_cursor", "app.connector"):
            _exec(migrated_url, f"DELETE FROM {table} WHERE source = 'seed-src'")  # noqa: S608


async def test_req094_state_none_pending_failed_created_and_retry(
    app_engine: AsyncEngine, worker: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.get(STATE)).json() == {"state": "none"}
        assert (await client.post(RETRY)).status_code == 202
        assert (await client.get(STATE)).json() == {"state": "pending"}
        assert (await client.post(RETRY)).status_code == 409
        _exec(
            migrated_url,
            "UPDATE app.job SET status = 'failed', finished_at = now(), last_error = 'Boom'"
            " WHERE kind = 'dashboards.seed'",
        )
        assert (await client.get(STATE)).json() == {"state": "failed"}
        assert (await client.post(RETRY)).status_code == 202
        assert _stored(migrated_url, JOBS) == [("failed",), ("queued",)]
        await _ensure(worker, A)
        assert (await client.get(STATE)).json() == {"state": "created"}
    async with _client(_app(app_engine, B)) as other:
        assert (await other.get(STATE)).json() == {"state": "none"}


async def test_req094_only_an_admin_reads_the_state_or_retries(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine, A, roles=("management",))) as client:
        assert (await client.get(STATE)).status_code == 403
        assert (await client.post(RETRY)).status_code == 403
