"""Request ID on audit entries (REQ-070, REQ-077), PostgreSQL 16 needed. Synthetic data only."""
# ruff: noqa: F811

from datetime import timedelta
from typing import Any

import pytest
import structlog
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.audit.writer import AuditEvent, AuditWriter
from aiad.logging import bind_request_id
from aiad.sync.queue import claim, enqueue
from aiad.sync.worker import ALL_LANES, process
from aiad.tenancy.context import TenantContext, tenant_session
from audit.test_audit import TENANT, USER, _rows, owner, writer  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import role_url as worker_role_url

pytestmark = pytest.mark.integration
RID = "0123456789abcdef0123456789abcdef"


@pytest.fixture(autouse=True)
def clean_context() -> Any:
    structlog.contextvars.clear_contextvars()
    yield
    structlog.contextvars.clear_contextvars()


def _event(**kw: Any) -> AuditEvent:
    return AuditEvent(tenant_id=TENANT, user_id=USER, step_type="question", status="ok", **kw)


@pytest.mark.req("REQ-070")
async def test_req070_entry_stores_the_request_id_of_the_current_request(
    writer: AuditWriter,
    owner: Engine,
) -> None:
    bind_request_id(RID)
    await writer.write(_event())
    assert [r["request_id"] for r in _rows(owner)] == [RID]


@pytest.mark.req("REQ-070")
async def test_req070_entry_without_bound_request_id_stores_null(
    writer: AuditWriter,
    owner: Engine,
) -> None:
    await writer.write(_event())
    assert [r["request_id"] for r in _rows(owner)] == [None]


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("bad", ["jane doe@example.test", "x" * 65, "a/b"])
async def test_req077_entry_with_an_unsafe_request_id_stores_null(
    writer: AuditWriter,
    owner: Engine,
    bad: str,
) -> None:
    bind_request_id(bad)
    await writer.write(_event())
    await writer.write(_event(request_id=bad))
    assert [r["request_id"] for r in _rows(owner)] == [None, None]


@pytest.mark.req("REQ-070")
async def test_req070_entry_of_a_job_stores_the_request_id_of_the_request_that_created_it(
    writer: AuditWriter,
    owner: Engine,
    migrated_url: str,
) -> None:
    engine: AsyncEngine = create_async_engine(worker_role_url(migrated_url, "aiad_worker"))
    try:
        bind_request_id(RID)
        async with tenant_session(engine, TenantContext(TENANT, "worker", ("worker",))) as session:
            assert await enqueue(session, TENANT, "audited", "high")
        structlog.contextvars.clear_contextvars()  # the worker runs outside the request

        async def handler(_s: AsyncSession, _j: Any) -> None:
            await writer.write(_event())

        job = await claim(engine, "w1", ALL_LANES, timedelta(minutes=5))
        assert job is not None
        await process(engine, {"audited": handler}, job)
    finally:
        await engine.dispose()
        with owner.begin() as conn:
            conn.execute(text("DELETE FROM app.job WHERE kind = 'audited'"))
    assert [r["request_id"] for r in _rows(owner)] == [RID]
