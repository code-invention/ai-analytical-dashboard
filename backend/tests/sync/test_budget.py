from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.budget import BudgetSnapshot, save_budget
from aiad.tenancy.worker import run_job
from sync.conftest import OTHER_TENANT, TENANT

pytestmark = pytest.mark.integration

ROWS = "SELECT * FROM app.source_budget WHERE source = :s"


async def _rows(engine: AsyncEngine, source: str, tenant: str) -> list[Any]:
    async def job(session: AsyncSession) -> list[Any]:
        return list((await session.execute(text(ROWS), {"s": source})).mappings().all())

    return await run_job(engine, tenant, job)


def _snapshot(used: int, remaining: int | None = None) -> BudgetSnapshot:
    return BudgetSnapshot(120, 120, used, remaining, datetime.now(UTC) + timedelta(seconds=3))


@pytest.fixture(autouse=True)
def _cleanup(source: str, migrated_url: str) -> Any:
    yield
    from sqlalchemy import create_engine

    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.source_budget WHERE source = :s"), {"s": source})
    engine.dispose()


@pytest.mark.req("REQ-011")
async def test_req011_budget_is_upserted_per_tenant_and_source(
    worker_engine: AsyncEngine, source: str
) -> None:
    await save_budget(worker_engine, TENANT, source, _snapshot(3, 90))
    await save_budget(worker_engine, TENANT, source, _snapshot(7, 80))
    (row,) = await _rows(worker_engine, source, TENANT)
    assert (row["requests_in_window"], row["remaining"], row["window_limit"]) == (7, 80, 120)
    assert row["throttled_until"] is not None


@pytest.mark.req("REQ-011")
async def test_req011_budget_rows_are_tenant_scoped(
    worker_engine: AsyncEngine, source: str
) -> None:
    await save_budget(worker_engine, TENANT, source, _snapshot(1))
    assert await _rows(worker_engine, source, OTHER_TENANT) == []


@pytest.mark.req("REQ-011")
async def test_req011_worker_cannot_write_another_tenants_budget(
    worker_engine: AsyncEngine, source: str
) -> None:
    async def job(session: AsyncSession) -> None:
        await session.execute(
            text(
                "INSERT INTO app.source_budget (tenant_id, source, window_limit, window_seconds)"
                " VALUES (:t, :s, 120, 120)"
            ),
            {"t": OTHER_TENANT, "s": source},
        )

    with pytest.raises(DBAPIError):
        await run_job(worker_engine, TENANT, job)
