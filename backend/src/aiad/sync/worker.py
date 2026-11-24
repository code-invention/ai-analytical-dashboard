"""Worker loop: WORKER_CONCURRENCY slots, the first one serves the high lane only (REQ-012).

A backfill can fill every low-lane slot, so the high-only slot keeps incremental syncs
within one poll interval. A job runs through `run_job`, which sets the job's tenant first.
"""

import asyncio
import contextlib
import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync import queue
from aiad.sync.queue import Job, Lane
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
Handler = Callable[[AsyncSession, Job], Awaitable[None]]
Registry = Mapping[str, Handler]

DEFAULT_LEASE = timedelta(minutes=15)
HIGH_ONLY: tuple[Lane, ...] = ("high",)
ALL_LANES: tuple[Lane, ...] = ("high", "low")


async def _heartbeat(engine: AsyncEngine, job: Job, lease: timedelta) -> None:
    """Renew the lease every third of its length, so a long job is never claimed twice."""
    while True:
        await asyncio.sleep(lease.total_seconds() / 3)
        try:
            await queue.renew(engine, job, lease)
        except Exception as error:
            # The next beat retries; the lease still has two thirds left.
            logger.error("job_renew_failed", error_type=type(error).__name__)


async def process(
    engine: AsyncEngine, registry: Registry, job: Job, lease: timedelta = DEFAULT_LEASE
) -> None:
    """Run one claimed job and record the result; the error class is the only thing stored."""
    handler = registry.get(job.kind)
    if handler is None:
        await queue.fail(engine, job, "UnknownJobKind", retry=False)
        logger.error("job_unknown_kind", tenant_id=job.tenant_id)
        return
    beat = asyncio.create_task(_heartbeat(engine, job, lease))
    try:
        await run_job(engine, job.tenant_id, lambda session: handler(session, job))
    except Exception as error:
        await queue.fail(engine, job, type(error).__name__)
        logger.error("job_failed", tenant_id=job.tenant_id, error_type=type(error).__name__)
        return
    finally:
        beat.cancel()
    await queue.complete(engine, job)


async def run_slot(
    engine: AsyncEngine,
    registry: Registry,
    *,
    worker: str,
    lanes: tuple[Lane, ...],
    poll_interval: float,
    lease: timedelta,
    stop: asyncio.Event,
) -> None:
    while not stop.is_set():
        try:
            job = await queue.claim(engine, worker, lanes, lease)
            if job is not None:
                await process(engine, registry, job, lease)
                continue
        except Exception as error:
            # A database outage must not end the worker; the next poll retries.
            logger.error("job_slot_error", error_type=type(error).__name__)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), poll_interval)


async def run_worker(
    engine: AsyncEngine,
    registry: Registry,
    *,
    concurrency: int,
    poll_interval: float,
    lease: timedelta,
    stop: asyncio.Event,
) -> None:
    """Run the slots until `stop` is set. Needs at least two slots: one high-only, one any."""
    if concurrency < 2:
        raise ValueError(
            "WORKER_CONCURRENCY must be at least 2 (one slot serves only the high lane)"
        )
    node = uuid.uuid4().hex[:8]
    slots = [
        run_slot(
            engine,
            registry,
            worker=f"{node}-{n}",
            lanes=HIGH_ONLY if n == 0 else ALL_LANES,
            poll_interval=poll_interval,
            lease=lease,
            stop=stop,
        )
        for n in range(concurrency)
    ]
    await asyncio.gather(*slots)
