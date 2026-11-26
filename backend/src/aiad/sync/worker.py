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
from structlog.contextvars import unbind_contextvars

from aiad.logging import bind_request_id
from aiad.sync import queue
from aiad.sync.queue import Job, Lane
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
Handler = Callable[[AsyncSession, Job], Awaitable[None]]
Registry = Mapping[str, Handler]

DEFAULT_LEASE = timedelta(minutes=15)
HIGH_ONLY: tuple[Lane, ...] = ("high",)
ALL_LANES: tuple[Lane, ...] = ("high", "low")


async def _heartbeat(engine: AsyncEngine, job: Job, lease: timedelta, lost: asyncio.Event) -> None:
    """Renew the lease every third of its length; set `lost` once another claim holds the job."""
    while True:
        await asyncio.sleep(lease.total_seconds() / 3)
        try:
            if not await queue.renew(engine, job, lease):
                lost.set()
                return
        except Exception as error:
            # The next beat retries; the lease still has two thirds left.
            logger.error("job_renew_failed", error_type=type(error).__name__)


def _log_unrecorded(outcome: bool, event: str, job: Job) -> None:
    if not outcome:
        logger.warning(event, tenant_id=job.tenant_id, kind=job.kind)


async def process(
    engine: AsyncEngine,
    registry: Registry,
    job: Job,
    lease: timedelta = DEFAULT_LEASE,
    stop: asyncio.Event | None = None,
) -> None:
    """Run one claimed job and record the result; the error class is the only thing stored.

    When the lease is lost, the job's work stops and nothing is recorded: the new holder owns it.
    When `stop` is set, the work is cancelled and the job is requeued, so a deploy does not
    leave the lease held until it expires.
    """
    # The slot task owns its context, so concurrent jobs never share an ID. The job's work and
    # heartbeat tasks copy it. A job without a stored ID (scheduler) gets a fresh one (REQ-070).
    bind_request_id(job.request_id or uuid.uuid4().hex)
    try:
        await _process(engine, registry, job, lease, stop)
    finally:
        unbind_contextvars("request_id")


async def _process(
    engine: AsyncEngine,
    registry: Registry,
    job: Job,
    lease: timedelta,
    stop: asyncio.Event | None,
) -> None:
    handler = registry.get(job.kind)
    if handler is None:
        _log_unrecorded(
            await queue.fail(engine, job, "UnknownJobKind", retry=False), "job_fail_dropped", job
        )
        logger.error("job_unknown_kind", tenant_id=job.tenant_id)
        return
    lost = asyncio.Event()
    stop = stop or asyncio.Event()
    beat = asyncio.create_task(_heartbeat(engine, job, lease, lost))
    work = asyncio.create_task(run_job(engine, job.tenant_id, lambda s: handler(s, job)))
    waiters = [asyncio.create_task(lost.wait()), asyncio.create_task(stop.wait())]
    try:
        await asyncio.wait({work, *waiters}, return_when=asyncio.FIRST_COMPLETED)
        if not work.done():
            work.cancel()
            with contextlib.suppress(BaseException):
                await work
    finally:
        beat.cancel()
        for waiter in waiters:
            waiter.cancel()
        if not work.done():
            work.cancel()
    if lost.is_set():
        logger.warning("job_lease_lost", tenant_id=job.tenant_id, kind=job.kind)
        return
    if work.cancelled():
        logger.info("job_requeued_on_stop", tenant_id=job.tenant_id, kind=job.kind)
        _log_unrecorded(await queue.fail(engine, job, "WorkerStopped"), "job_fail_dropped", job)
        return
    error = work.exception()
    if error is not None:
        logger.error("job_failed", tenant_id=job.tenant_id, error_type=type(error).__name__)
        _log_unrecorded(
            await queue.fail(engine, job, type(error).__name__), "job_fail_dropped", job
        )
        return
    _log_unrecorded(await queue.complete(engine, job), "job_complete_dropped", job)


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
                await process(engine, registry, job, lease, stop)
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
