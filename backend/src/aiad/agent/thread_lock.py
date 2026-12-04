"""Advisory lock of one checkpointer thread: one graph run writes to a thread at a time (REQ-035).

The lock is transaction-level, so the end of the transaction always releases it, even on a
pooled connection (ADR-006, Amendment 2026-12-04).
"""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

_TRY = text(
    "SELECT pg_try_advisory_xact_lock(hashtextextended('aiad.agent.thread:' || :thread, 0))"
)
_POLL_SECONDS = 0.05


class ThreadBusyError(Exception):
    """Another run holds the lock of this thread."""


@asynccontextmanager
async def thread_lock(
    engine: AsyncEngine, thread: str, *, wait_seconds: float
) -> AsyncIterator[None]:
    """Hold the advisory lock of one thread; ThreadBusyError when not taken in time.

    wait_seconds=0 makes exactly one try.
    """
    deadline = time.monotonic() + wait_seconds
    async with engine.connect() as conn, conn.begin():
        while not (await conn.execute(_TRY, {"thread": thread})).scalar_one():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ThreadBusyError(thread)
            await asyncio.sleep(min(_POLL_SECONDS, remaining))
        yield
