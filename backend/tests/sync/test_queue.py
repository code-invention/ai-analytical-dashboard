import asyncio
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.sync import queue
from aiad.sync.queue import Job, Lane, backoff, claim, enqueue
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, role_url

pytestmark = pytest.mark.integration
LEASE = timedelta(minutes=5)
ALL_LANES: tuple[Lane, ...] = ("high", "low")
SOURCE = "queue-test-source"


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine: seeds rows with controlled values and removes them afterwards."""
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.job"))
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
async def test_req012_incremental_job_is_taken_before_an_older_backfill(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "low", "backfill", run_after="2020-01-01")
    seed(owner, TENANT, "high", "incremental")
    first, second = await take(worker), await take(worker)
    assert (first.kind, second.kind) == ("incremental", "backfill")


@pytest.mark.req("REQ-012")
async def test_req012_same_lane_jobs_alternate_between_tenants(
    owner: Engine, worker: AsyncEngine
) -> None:
    for _ in range(2):
        seed(owner, TENANT, "low")
    for _ in range(2):
        seed(owner, OTHER_TENANT, "low")
    taken = [await take(worker) for _ in range(4)]
    assert [j.tenant_id for j in taken] == [TENANT, OTHER_TENANT, TENANT, OTHER_TENANT]


@pytest.mark.req("REQ-012")
async def test_req012_two_concurrent_workers_never_take_the_same_job_and_alternate(
    owner: Engine, worker: AsyncEngine
) -> None:
    for _ in range(3):
        seed(owner, TENANT, "low")
    for _ in range(3):
        seed(owner, OTHER_TENANT, "low")
    pairs = [await asyncio.gather(take(worker, "w1"), take(worker, "w2")) for _ in range(3)]
    assert len({j.id for pair in pairs for j in pair}) == 6
    for pair in pairs:
        assert {j.tenant_id for j in pair} == {TENANT, OTHER_TENANT}


@pytest.mark.req("REQ-012")
async def test_req012_job_due_later_is_not_taken(owner: Engine, worker: AsyncEngine) -> None:
    seed(owner, TENANT, "high", run_after="2999-01-01")
    assert await claim(worker, "w1", ALL_LANES, LEASE) is None


@pytest.mark.req("REQ-012")
def test_req012_pg_policies_on_app_job_has_no_for_all(owner: Engine) -> None:
    with owner.connect() as conn:
        cmds = conn.execute(
            text("SELECT cmd FROM pg_policies WHERE schemaname = 'app' AND tablename = 'job'")
        ).scalars()
        commands = set(cmds)
    assert commands == {"SELECT", "INSERT", "UPDATE", "DELETE"}


@pytest.mark.req("REQ-012")
async def test_req012_aiad_app_sees_and_inserts_its_own_tenant_only(
    owner: Engine,
    migrated_url: str,  # noqa: F811
) -> None:
    seed(owner, TENANT, "high")
    seed(owner, OTHER_TENANT, "high")
    engine = create_async_engine(role_url(migrated_url, "aiad_app"), pool_size=1)
    try:
        ctx = TenantContext(TENANT, "u", ("management",))
        async with tenant_session(engine, ctx) as session:
            seen = (await session.execute(text("SELECT tenant_id FROM app.job"))).scalars().all()
            assert list(seen) == [TENANT]
            assert await enqueue(session, TENANT, "k", "high")
        with pytest.raises(DBAPIError):
            async with tenant_session(engine, ctx) as session:
                await enqueue(session, OTHER_TENANT, "k", "high")
        with pytest.raises(DBAPIError):
            async with tenant_session(engine, ctx) as session:
                await session.execute(text("UPDATE app.job SET status = 'failed'"))
        with pytest.raises(DBAPIError):  # INSERT is granted on the enqueue columns only
            async with tenant_session(engine, ctx) as session:
                await session.execute(
                    text(
                        "INSERT INTO app.job (tenant_id, lane, kind, attempts)"
                        " VALUES (:t, 'high', 'k', 4)"
                    ),
                    {"t": TENANT},
                )
    finally:
        await engine.dispose()


@pytest.mark.req("REQ-092")
@pytest.mark.req("REQ-066")
async def test_req092_app_role_moves_only_own_queued_job(
    owner: Engine,
    migrated_url: str,  # noqa: F811
) -> None:
    later = "2999-01-01"
    seed(owner, TENANT, "low", "sync.backfill", dedupe_key="own-queued", run_after=later)
    seed(owner, OTHER_TENANT, "low", "sync.backfill", dedupe_key="other", run_after=later)
    seed(
        owner,
        TENANT,
        "low",
        "sync.backfill",
        dedupe_key="own-running",
        status="running",
        attempts=1,
        locked_by="w",
        locked_until="2999-01-01",
        run_after=later,
    )
    seed(owner, TENANT, "high", "sync.incremental", dedupe_key="own-other-kind", run_after=later)
    move = text("UPDATE app.job SET run_after = now() WHERE dedupe_key = :k RETURNING id")
    engine = create_async_engine(role_url(migrated_url, "aiad_app"), pool_size=1)
    try:
        ctx = TenantContext(TENANT, "u", ("admin",))
        for key in ("other", "own-running", "own-other-kind"):  # (a) (b) and least privilege
            async with tenant_session(engine, ctx) as session:
                assert (await session.execute(move, {"k": key})).all() == []
        with pytest.raises(DBAPIError):  # a time in the future is refused
            async with tenant_session(engine, ctx) as session:
                await session.execute(
                    text("UPDATE app.job SET run_after = now() + interval '1 day'")
                )
        with pytest.raises(DBAPIError):  # (c) only run_after is granted
            async with tenant_session(engine, ctx) as session:
                await session.execute(text("UPDATE app.job SET status = 'done'"))
        async with tenant_session(engine, ctx) as session:  # (d)
            assert len((await session.execute(move, {"k": "own-queued"})).all()) == 1
    finally:
        await engine.dispose()
    moved = {r["dedupe_key"]: r["run_after"].year for r in rows(owner)}
    assert moved["own-queued"] < 2999
    assert [moved[k] for k in ("other", "own-running", "own-other-kind")] == [2999] * 3


@pytest.mark.req("REQ-012")
async def test_req012_worker_sees_all_tenants_but_cannot_retarget_or_early_delete(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high", status="done", finished_at="2020-01-01")
    seed(owner, OTHER_TENANT, "high", status="done", finished_at="2999-01-01")
    seed(owner, OTHER_TENANT, "low")
    async with worker.connect() as conn:
        assert (await conn.execute(text("SELECT count(*) FROM app.job"))).scalar_one() == 3
    with pytest.raises(DBAPIError):
        async with worker.begin() as conn:
            await conn.execute(text("UPDATE app.job SET tenant_id = 'eval'"))
    async with worker.begin() as conn:
        deleted = await conn.execute(text("DELETE FROM app.job"))
    assert deleted.rowcount == 1  # only the finished job older than the retention
    with pytest.raises(DBAPIError):
        async with worker.begin() as conn:  # no tenant context: the insert has no tenant match
            await conn.execute(
                text("INSERT INTO app.job (tenant_id, lane, kind) VALUES ('eval', 'high', 'k')")
            )


@pytest.mark.req("REQ-012")
async def test_req012_failed_job_is_retried_with_backoff_until_attempts_are_used(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high", max_attempts=2)
    await queue.fail(worker, await take(worker), "RuntimeError")
    (row,) = rows(owner)
    assert (row["status"], row["attempts"], row["last_error"]) == ("queued", 1, "RuntimeError")
    assert row["locked_until"] is None
    assert row["run_after"] > row["started_at"] + timedelta(seconds=25)
    assert await claim(worker, "w1", ALL_LANES, LEASE) is None  # waits for the backoff
    with owner.begin() as conn:
        conn.execute(text("UPDATE app.job SET run_after = now()"))
    await queue.fail(worker, await take(worker), "RuntimeError")
    (row,) = rows(owner)
    assert (row["status"], row["attempts"], row["finished_at"] is not None) == ("failed", 2, True)


@pytest.mark.req("REQ-012")
async def test_req012_renew_extends_the_lease_of_the_owner_only(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high")
    job = await take(worker)
    before = rows(owner)[0]["locked_until"]
    await queue.renew(worker, job, timedelta(hours=1))
    assert rows(owner)[0]["locked_until"] > before + timedelta(minutes=30)
    stranger = Job(**{**job.__dict__, "worker": "someone-else"})
    await queue.renew(worker, stranger, timedelta(hours=9))
    assert rows(owner)[0]["locked_until"] < before + timedelta(hours=2)


@pytest.mark.req("REQ-012")
def test_req012_backoff_doubles_and_is_capped() -> None:
    assert [backoff(n).total_seconds() for n in (1, 2, 3)] == [30, 60, 120]
    assert backoff(30) == queue.BACKOFF_CAP


@pytest.mark.req("REQ-012")
async def test_req012_enqueue_with_the_same_dedupe_key_is_a_no_op_while_the_job_is_open(
    owner: Engine, worker: AsyncEngine
) -> None:
    async def add() -> bool:
        async def job(session: AsyncSession) -> bool:
            return await enqueue(session, TENANT, "k", "high", dedupe_key="incremental:x")

        return await run_job(worker, TENANT, job)

    assert await add()
    assert not await add()
    claimed = await take(worker)
    assert not await add()  # still open while running
    await queue.complete(worker, claimed)
    assert await add()
    assert len(rows(owner)) == 2


@pytest.mark.req("REQ-012")
async def test_req012_expired_lease_is_taken_over_and_exhausted_job_is_failed(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high")
    first = await claim(worker, "w1", ALL_LANES, timedelta(seconds=-1))
    assert first is not None
    second = await take(worker, "w2")
    assert (second.id, second.attempts) == (first.id, 2)
    await queue.complete(worker, first)  # the old owner no longer holds the lease
    assert rows(owner)[0]["status"] == "running"
    with owner.begin() as conn:
        conn.execute(
            text(
                "UPDATE app.job SET attempts = max_attempts,"
                " locked_until = now() - interval '1 second'"
            )
        )
    assert await claim(worker, "w2", ALL_LANES, LEASE) is None
    (row,) = rows(owner)
    assert (row["status"], row["last_error"]) == ("failed", "LeaseExpired")


@pytest.mark.req("REQ-012")
async def test_req012_stale_attempt_cannot_renew_complete_or_fail_the_reclaimed_job(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high")
    stale = await claim(worker, "w1", ALL_LANES, timedelta(seconds=-1))
    assert stale is not None
    current = await take(worker, "w1")  # same worker name, next attempt
    assert (current.id, current.attempts) == (stale.id, 2)
    assert not await queue.renew(worker, stale, timedelta(hours=9))
    assert not await queue.complete(worker, stale)
    assert not await queue.fail(worker, stale, "RuntimeError")
    assert not await queue.fail(worker, stale, "RuntimeError", retry=False)
    (row,) = rows(owner)
    assert (row["status"], row["attempts"], row["last_error"]) == ("running", 2, None)
    assert await queue.renew(worker, current, LEASE)
    assert await queue.complete(worker, current)
    assert rows(owner)[0]["status"] == "done"
    assert not await queue.complete(worker, current)  # no longer running


@pytest.mark.req("REQ-077")
async def test_req077_fail_stores_only_a_class_name_shaped_error(
    owner: Engine, worker: AsyncEngine
) -> None:
    seed(owner, TENANT, "high", max_attempts=1)
    await queue.fail(worker, await take(worker), "customer 4711: john@example.com")
    assert rows(owner)[0]["last_error"] == "InvalidErrorType"
    seed(owner, TENANT, "high", max_attempts=1)
    await queue.fail(worker, await take(worker), "httpx.ReadTimeout")
    assert rows(owner, status="failed")[1]["last_error"] == "httpx.ReadTimeout"


@pytest.mark.req("REQ-012")
def test_req012_worker_tenants_is_a_hardened_definer_function_for_the_worker_only(
    owner: Engine,
) -> None:
    with owner.connect() as conn:
        row = conn.execute(
            text(
                "SELECT p.prosecdef, p.proconfig::text AS proconfig,"
                " has_function_privilege('aiad_app', p.oid, 'EXECUTE') AS app_ok,"
                " has_function_privilege('aiad_worker', p.oid, 'EXECUTE') AS worker_ok,"
                " has_function_privilege('aiad_ai', p.oid, 'EXECUTE') AS ai_ok,"
                " has_function_privilege('public', p.oid, 'EXECUTE') AS public_ok"
                " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
                " WHERE n.nspname = 'app' AND p.proname = 'worker_tenants'"
            )
        ).one()
    assert row.prosecdef
    assert "search_path=pg_catalog, pg_temp" in row.proconfig
    assert (row.app_ok, row.worker_ok, row.ai_ok, row.public_ok) == (False, True, False, False)
