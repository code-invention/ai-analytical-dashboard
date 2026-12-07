"""Thread advisory lock on Postgres with role aiad_app (REQ-035)."""

import asyncio
import time
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.agent.thread_lock import ThreadBusyError, thread_lock
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    url = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD")
    eng = create_async_engine(url, pool_size=1, max_overflow=0)
    yield eng
    await eng.dispose()


@pytest.fixture
async def wide(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    url = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD")
    eng = create_async_engine(url)
    yield eng
    await eng.dispose()


@pytest.mark.req("REQ-035")
async def test_req035_a_second_holder_with_no_wait_gets_busy_at_once(wide: AsyncEngine) -> None:
    async with thread_lock(wide, "t-busy", wait_seconds=0):
        start = time.monotonic()
        with pytest.raises(ThreadBusyError):
            async with thread_lock(wide, "t-busy", wait_seconds=0):
                pytest.fail("the lock must not be taken")
        assert time.monotonic() - start < 1


@pytest.mark.req("REQ-035")
async def test_req035_a_waiter_gets_the_lock_after_the_release(wide: AsyncEngine) -> None:
    leaving = asyncio.Event()

    async def hold() -> None:
        async with thread_lock(wide, "t-wait", wait_seconds=0):
            await asyncio.sleep(0.3)
            # The lock frees at COMMIT in the exit below, so this is set before any release.
            leaving.set()

    holder = asyncio.create_task(hold())
    await asyncio.sleep(0.1)
    async with thread_lock(wide, "t-wait", wait_seconds=5):
        assert leaving.is_set()  # the lock came only after the holder left
    await holder


@pytest.mark.req("REQ-035")
async def test_req035_a_waiter_gives_up_after_wait_seconds(wide: AsyncEngine) -> None:
    async with thread_lock(wide, "t-late", wait_seconds=0):
        start = time.monotonic()
        with pytest.raises(ThreadBusyError):
            async with thread_lock(wide, "t-late", wait_seconds=0.3):
                pytest.fail("the lock must not be taken")
        assert 0.25 <= time.monotonic() - start < 2


@pytest.mark.req("REQ-035")
async def test_req035_two_threads_do_not_block_each_other(wide: AsyncEngine) -> None:
    async with thread_lock(wide, "t-one", wait_seconds=0):
        async with thread_lock(wide, "t-two", wait_seconds=0):
            pass


class Boom(Exception): ...


@pytest.mark.req("REQ-035")
@pytest.mark.parametrize("how", ["normal", "raise", "cancel"])
async def test_req035_the_lock_is_free_after_every_exit(wide: AsyncEngine, how: str) -> None:
    thread = f"t-exit-{how}"
    entered = asyncio.Event()

    async def hold() -> None:
        async with thread_lock(wide, thread, wait_seconds=0):
            entered.set()
            if how == "raise":
                raise Boom
            if how == "cancel":
                await asyncio.sleep(30)

    task = asyncio.create_task(hold())
    await entered.wait()
    if how == "cancel":
        task.cancel()
    expected = {"normal": None, "raise": Boom, "cancel": asyncio.CancelledError}[how]
    if expected is None:
        await task
    else:
        with pytest.raises(expected):
            await task
    async with thread_lock(wide, thread, wait_seconds=0):
        pass


@pytest.mark.req("REQ-035")
async def test_req035_a_pooled_connection_holds_no_lock_after_release(engine: AsyncEngine) -> None:
    # One pooled connection: the next use is the same session, so a leaked lock would show.
    async with thread_lock(engine, "t-pool", wait_seconds=0):
        pass
    async with engine.connect() as conn:
        held = (
            await conn.execute(
                text(
                    "SELECT count(*) FROM pg_locks WHERE locktype = 'advisory'"
                    " AND pid = pg_backend_pid()"
                )
            )
        ).scalar_one()
    assert held == 0
    async with thread_lock(engine, "t-pool", wait_seconds=0):
        pass
