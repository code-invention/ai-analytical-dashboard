import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
import structlog.testing
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.sync import outbox
from aiad.sync.outbox import ROUTES, Event, Route, dispatch, publish
from aiad.sync.scheduler import OUTBOX_DISPATCH, _dispatch_tick, build_scheduler
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url

pytestmark = pytest.mark.integration


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine: reads rows past RLS and removes them afterwards."""
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.job"))
        conn.execute(text("DELETE FROM app.outbox_event"))
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=4)
    yield engine
    await engine.dispose()


def make_event(tenant: str = TENANT) -> Event:
    return Event(
        event_id=uuid.uuid4(),
        tenant_id=tenant,
        source="notion",
        entity="document",
        entity_id="0123456789abcdef0123456789abcdef",
        action="updated",
        occurred_at=datetime(2026, 11, 3, 10, 42, tzinfo=UTC),
    )


async def publish_as_worker(worker: AsyncEngine, event: Event) -> bool:
    return await run_job(worker, event.tenant_id, lambda s: publish(s, event))


def count(owner: Engine, table: str, **where: str) -> int:
    clause = " AND ".join(f"{c} = :{c}" for c in where) or "true"
    with owner.connect() as conn:
        sql = f"SELECT count(*) FROM {table} WHERE {clause}"  # noqa: S608
        return int(conn.execute(text(sql), where).scalar_one())


@pytest.mark.req("REQ-001")
async def test_req001_rolled_back_data_change_leaves_no_event_and_no_job(
    owner: Engine, worker: AsyncEngine
) -> None:
    async def change_then_fail(session: AsyncSession) -> None:
        await publish(session, make_event())
        raise RuntimeError("data change failed")

    with pytest.raises(RuntimeError):
        await run_job(worker, TENANT, change_then_fail)

    assert await dispatch(worker) == 0
    assert count(owner, "app.outbox_event") == 0
    assert count(owner, "app.job") == 0


@pytest.mark.req("REQ-001")
async def test_req001_dispatch_turns_one_event_into_one_job_per_route(
    owner: Engine, worker: AsyncEngine
) -> None:
    event = make_event()
    assert await publish_as_worker(worker, event)

    assert await dispatch(worker) == 1

    with owner.connect() as conn:
        jobs = conn.execute(text("SELECT kind, lane, payload, tenant_id FROM app.job")).mappings()
        by_kind: dict[str, Any] = {job["kind"]: job for job in jobs}
    assert {kind: job["lane"] for kind, job in by_kind.items()} == {
        route.kind: route.lane for route in ROUTES
    }
    assert by_kind["index.update"]["payload"] == {
        "event_id": str(event.event_id),
        "source": "notion",
        "entity": "document",
        "entity_id": "0123456789abcdef0123456789abcdef",
        "action": "updated",
    }
    assert {job["tenant_id"] for job in by_kind.values()} == {TENANT}
    assert count(owner, "app.outbox_event", event_id=str(event.event_id)) == 1


@pytest.mark.req("REQ-001")
async def test_req001_same_event_twice_gives_one_event_and_one_job_per_route(
    owner: Engine, worker: AsyncEngine
) -> None:
    event = make_event()
    assert await publish_as_worker(worker, event) is True
    assert await publish_as_worker(worker, event) is False

    assert await dispatch(worker) == 1
    assert await dispatch(worker) == 0

    assert count(owner, "app.outbox_event") == 1
    assert count(owner, "app.job") == len(ROUTES)
    assert count(owner, "app.job", kind="index.update") == 1


@pytest.mark.req("REQ-001")
async def test_req001_an_open_job_with_the_same_key_is_not_duplicated(
    owner: Engine, worker: AsyncEngine
) -> None:
    event = make_event()
    await publish_as_worker(worker, event)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.job (tenant_id, lane, kind, dedupe_key)"
                " VALUES (:t, 'high', 'index.update', :k)"
            ),
            {"t": TENANT, "k": f"index.update:{event.event_id}"},
        )

    await dispatch(worker)

    assert count(owner, "app.job", kind="index.update") == 1


@pytest.mark.req("REQ-016")
async def test_req016_each_tenant_event_becomes_a_job_of_its_own_tenant(
    owner: Engine, worker: AsyncEngine
) -> None:
    await publish_as_worker(worker, make_event(TENANT))
    await publish_as_worker(worker, make_event(OTHER_TENANT))

    assert await dispatch(worker) == 2

    for tenant in (TENANT, OTHER_TENANT):
        assert count(owner, "app.job", tenant_id=tenant) == len(ROUTES)


@pytest.mark.req("REQ-016")
async def test_req016_a_tenant_cannot_publish_for_or_read_another_tenant(
    owner: Engine,
    migrated_url: str,  # noqa: F811
    worker: AsyncEngine,
) -> None:
    await publish_as_worker(worker, make_event(OTHER_TENANT))
    app = create_async_engine(role_url(migrated_url, "aiad_app"), pool_size=1)
    context = TenantContext(TENANT, "user-1", ("management",))
    try:
        async with tenant_session(app, context) as session:
            seen = (await session.execute(text("SELECT count(*) FROM app.outbox_event"))).scalar()
            assert seen == 0
        with pytest.raises(DBAPIError):
            async with tenant_session(app, context) as session:
                await publish(session, make_event(OTHER_TENANT))
        async with tenant_session(app, context) as session:
            assert await publish(session, make_event(TENANT))
    finally:
        await app.dispose()
    assert count(owner, "app.outbox_event") == 2


@pytest.mark.req("REQ-001")
async def test_req001_dispatch_creates_jobs_only_for_the_given_routes(
    owner: Engine, worker: AsyncEngine
) -> None:
    await publish_as_worker(worker, make_event())

    await dispatch(worker, (Route("link.suggest", "low"),))

    assert count(owner, "app.job") == 1
    assert count(owner, "app.job", kind="link.suggest") == 1


@pytest.mark.req("REQ-001")
async def test_req001_dispatch_works_in_batches(owner: Engine, worker: AsyncEngine) -> None:
    for _ in range(3):
        await publish_as_worker(worker, make_event())

    assert await dispatch(worker, batch=2) == 2
    assert await dispatch(worker, batch=2) == 1
    assert count(owner, "app.job", kind="index.update") == 3


@pytest.mark.req("REQ-001")
async def test_req001_one_failing_tenant_does_not_stop_the_others(
    owner: Engine, worker: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await publish_as_worker(worker, make_event(TENANT))
    await publish_as_worker(worker, make_event(OTHER_TENANT))
    real = outbox._dispatch_tenant

    async def flaky(session: AsyncSession, tenant: str, routes: Any, batch: int) -> int:
        if tenant == TENANT:
            raise RuntimeError("boom")
        return await real(session, tenant, routes, batch)

    monkeypatch.setattr(outbox, "_dispatch_tenant", flaky)
    with structlog.testing.capture_logs() as logs:
        assert await dispatch(worker) == 1

    assert count(owner, "app.job", tenant_id=OTHER_TENANT) == len(ROUTES)
    assert count(owner, "app.job", tenant_id=TENANT) == 0
    assert [(e["event"], e["error_type"]) for e in logs] == [
        ("outbox_tenant_failed", "RuntimeError")
    ]


@pytest.mark.req("REQ-021")
async def test_req021_scheduler_dispatches_only_when_every_route_has_a_handler(
    worker: AsyncEngine,
) -> None:
    async def noop(_s: AsyncSession, _j: Any) -> None:
        return None

    def dispatch_jobs(registry: dict[str, Any]) -> list[Any]:
        jobs = build_scheduler(worker, registry).get_jobs()
        return [j for j in jobs if j.id == OUTBOX_DISPATCH]

    assert dispatch_jobs({}) == []
    assert dispatch_jobs({"people.match": noop}) == []
    (job,) = dispatch_jobs({route.kind: noop for route in ROUTES})
    assert job.args[1] == ROUTES


@pytest.mark.req("REQ-021")
async def test_req021_failed_dispatch_tick_is_logged_and_does_not_raise(
    worker: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*_a: Any, **_k: Any) -> int:
        raise RuntimeError("down")

    monkeypatch.setattr("aiad.sync.scheduler.dispatch", broken)
    with structlog.testing.capture_logs() as logs:
        await _dispatch_tick(worker, ROUTES)
    assert [e["event"] for e in logs] == ["outbox_tick_failed"]


@pytest.mark.req("REQ-021")
async def test_req021_dispatch_queues_index_jobs_only_for_teamos_documents(
    owner: Engine, worker: AsyncEngine
) -> None:
    other = (("moco", "time_entry"), ("notion", "client"), ("jira", "document"))
    for source, entity in other:
        event = replace(make_event(), event_id=uuid.uuid4(), source=source, entity=entity)
        await publish_as_worker(worker, event)
    wanted = make_event()
    await publish_as_worker(worker, wanted)

    assert await dispatch(worker) == 4

    with owner.connect() as conn:
        queued = conn.execute(text("SELECT payload->>'event_id' FROM app.job")).scalars().all()
    assert queued == [str(wanted.event_id)]
