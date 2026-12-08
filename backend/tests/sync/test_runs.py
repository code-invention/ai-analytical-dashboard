from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.sync import runs
from aiad.sync.raw_writer import WriteCounts, write_raw
from aiad.sync.runs import record_run
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from sync.conftest import OTHER_TENANT, TENANT, role_url
from sync.fake import FakeConnector

pytestmark = pytest.mark.integration

RUNS = "SELECT * FROM app.sync_run WHERE source = :s"
CURSORS = "SELECT 1 FROM app.sync_cursor WHERE source = :s"


async def _runs(engine: AsyncEngine, source: str, tenant: str = TENANT) -> list[Any]:
    async def job(session: AsyncSession) -> list[Any]:
        return list((await session.execute(text(RUNS), {"s": source})).mappings().all())

    return await run_job(engine, tenant, job)


@pytest.mark.req("REQ-001")
async def test_req001_successful_run_leaves_one_complete_row(
    worker_engine: AsyncEngine, source: str
) -> None:
    connector = FakeConnector(source)
    async with record_run(worker_engine, TENANT, source, "backfill") as counts:
        async for page in connector.backfill(None):

            async def job(session: AsyncSession, records: Any = page.records) -> Any:
                return await write_raw(session, TENANT, connector.describe(), records)

            counts.add(await run_job(worker_engine, TENANT, job), len(page.records))
    (row,) = await _runs(worker_engine, source)
    assert (row["tenant_id"], row["source"], row["job_type"]) == (TENANT, source, "backfill")
    assert (row["status"], row["error"]) == ("success", None)
    assert (row["records_read"], row["records_written"], row["records_unchanged"]) == (2, 2, 0)
    assert row["started_at"] <= row["ended_at"]


@pytest.mark.req("REQ-001")
async def test_req001_failed_run_leaves_a_failed_row_with_the_error_class_only(
    worker_engine: AsyncEngine, source: str
) -> None:
    with pytest.raises(RuntimeError):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise RuntimeError("record content must not be logged")
    (row,) = await _runs(worker_engine, source)
    assert (row["status"], row["error"]) == ("failed", "RuntimeError")
    assert row["ended_at"] is not None


@pytest.mark.req("REQ-001")
async def test_req001_unknown_job_type_is_rejected(worker_engine: AsyncEngine) -> None:
    with pytest.raises(ValueError, match="job type"):
        async with record_run(worker_engine, TENANT, "fake", "nightly"):
            pass


@pytest.mark.req("REQ-016")
async def test_req016_api_role_reads_own_tenant_runs_for_admin_only(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    async with record_run(worker_engine, TENANT, source, "reconcile"):
        pass
    async with record_run(worker_engine, OTHER_TENANT, source, "reconcile"):
        pass
    app_engine = create_async_engine(role_url(migrated_url, "aiad_app"))
    try:

        async def count(tenant: str, roles: tuple[str, ...]) -> int:
            async with tenant_session(app_engine, TenantContext(tenant, "u", roles)) as session:
                return len((await session.execute(text(RUNS), {"s": source})).all())

        assert await count(TENANT, ("admin",)) == 1
        assert await count(TENANT, ("management",)) == 1
        assert await count(OTHER_TENANT, ("admin",)) == 1
        assert await count(TENANT, ("guest",)) == 0
        async with tenant_session(app_engine, TenantContext(TENANT, "u", ("admin",))) as session:
            with pytest.raises(DBAPIError, match="permission denied"):
                await session.execute(text("DELETE FROM app.sync_run"))
    finally:
        await app_engine.dispose()


@pytest.mark.req("REQ-016")
async def test_req016_cursor_is_per_tenant_and_hidden_from_the_api_role(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    async def seed(session: AsyncSession) -> None:
        await session.execute(
            text(
                "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
                " VALUES (:t, :s, 'backfill', to_jsonb('page-2'::text))"
            ),
            {"t": TENANT, "s": source},
        )

    async def read(session: AsyncSession) -> int:
        return len((await session.execute(text(CURSORS), {"s": source})).all())

    owner = create_engine(migrated_url)
    with owner.begin() as conn:  # the worker only reads app.connector
        conn.execute(
            text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s)"),
            {"t": TENANT, "s": source},
        )
    owner.dispose()
    await run_job(worker_engine, TENANT, seed)
    assert await run_job(worker_engine, TENANT, read) == 1
    assert await run_job(worker_engine, OTHER_TENANT, read) == 0
    app_engine = create_async_engine(role_url(migrated_url, "aiad_app"))
    try:
        async with tenant_session(app_engine, TenantContext(TENANT, "u", ("admin",))) as session:
            with pytest.raises(DBAPIError, match="permission denied"):
                await read(session)
    finally:
        await app_engine.dispose()


@pytest.mark.req("REQ-016")
async def test_req016_admin_edits_own_connector_but_not_another_tenants(
    migrated_url: str, source: str
) -> None:
    app_engine = create_async_engine(role_url(migrated_url, "aiad_app"))
    insert = text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s)")
    admin = TenantContext(TENANT, "u", ("admin",))
    try:
        async with tenant_session(app_engine, admin) as session:
            await session.execute(insert, {"t": TENANT, "s": source})
        async with tenant_session(app_engine, admin) as session:
            with pytest.raises(DBAPIError, match="row-level security"):
                await session.execute(insert, {"t": OTHER_TENANT, "s": source})
    finally:
        await app_engine.dispose()


@pytest.mark.req("REQ-001")
async def test_req001_read_count_is_the_number_of_records_in_the_pages(
    worker_engine: AsyncEngine, source: str
) -> None:
    async with record_run(worker_engine, TENANT, source, "incremental") as counts:
        counts.add(WriteCounts(written=1, unchanged=0), read=3)  # a page repeated two keys
    (row,) = await _runs(worker_engine, source)
    assert (row["records_read"], row["records_written"]) == (3, 1)


@pytest.mark.req("REQ-001")
async def test_req001_failed_close_does_not_hide_the_job_error(
    worker_engine: AsyncEngine, source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0
    real = run_job

    async def flaky(engine: AsyncEngine, tenant_id: str, job: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ConnectionError("close failed")
        return await real(engine, tenant_id, job)

    monkeypatch.setattr(runs, "run_job", flaky)
    with pytest.raises(RuntimeError, match="job error"):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise RuntimeError("job error")
    assert calls == 2


@pytest.mark.req("REQ-058")
async def test_req058_the_run_id_is_set_on_the_counters_and_matches_the_row(
    worker_engine: AsyncEngine, source: str
) -> None:
    async with record_run(worker_engine, TENANT, source, "reconcile") as counts:
        assert counts.run_id is not None
    (row,) = await _runs(worker_engine, source)
    assert row["id"] == counts.run_id


def _status_error(status: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://source.invalid/items")
    return httpx.HTTPStatusError(
        "secret-looking text", request=request, response=httpx.Response(status, request=request)
    )


@pytest.mark.req("REQ-088")
@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("status", [401, 403])
async def test_req088_a_401_or_403_stores_source_access_rejected(
    worker_engine: AsyncEngine, source: str, status: int
) -> None:
    with pytest.raises(httpx.HTTPStatusError):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise _status_error(status)
    (row,) = await _runs(worker_engine, source)
    assert (row["status"], row["error"]) == ("failed", "SourceAccessRejected")


@pytest.mark.req("REQ-088")
async def test_req088_a_wrapped_401_stores_source_access_rejected(
    worker_engine: AsyncEngine, source: str
) -> None:
    with pytest.raises(RuntimeError):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise RuntimeError("wrapped") from _status_error(401)
    (row,) = await _runs(worker_engine, source)
    assert row["error"] == "SourceAccessRejected"


@pytest.mark.req("REQ-058")
@pytest.mark.parametrize("status", [404, 500])
async def test_req058_other_http_errors_keep_http_status_error(
    worker_engine: AsyncEngine, source: str, status: int
) -> None:
    with pytest.raises(httpx.HTTPStatusError):
        async with record_run(worker_engine, TENANT, source, "incremental"):
            raise _status_error(status)
    (row,) = await _runs(worker_engine, source)
    assert row["error"] == "HTTPStatusError"
