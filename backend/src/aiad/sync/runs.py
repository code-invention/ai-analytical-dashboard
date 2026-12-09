"""Run log in app.sync_run (REQ-001, REQ-058).

The row is written in its own transactions, so a failed job (rolled back) still leaves a
'failed' row. `error` holds the exception class only: no record content in logs (REQ-077).
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import httpx
import structlog
from sqlalchemy import func, insert, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.model.sync import SyncRun
from aiad.sync.alerts import notify_failed_sync
from aiad.sync.oauth_tokens import OAuthClientRejected
from aiad.sync.raw_writer import WriteCounts
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
JOB_TYPES = ("backfill", "incremental", "reconcile")
# Stored in place of HTTPStatusError when the source answers 401 or 403 (AIAD-403).
ACCESS_REJECTED_ERROR = "SourceAccessRejected"
_REJECTED_STATUSES = (401, 403)


def error_class(exc: BaseException) -> str:
    """The class name to store for a failed run: no status text, URL or header (REQ-077)."""
    if isinstance(exc, OAuthClientRejected):
        return ACCESS_REJECTED_ERROR
    seen: BaseException | None = exc
    for _ in range(5):
        if seen is None:
            break
        if (
            isinstance(seen, httpx.HTTPStatusError)
            and seen.response.status_code in _REJECTED_STATUSES
        ):
            return ACCESS_REJECTED_ERROR
        seen = seen.__cause__
    return type(exc).__name__


@dataclass
class RunCounts:
    read: int = 0
    written: int = 0
    unchanged: int = 0
    by_entity: dict[str, dict[str, int]] = field(default_factory=dict)
    run_id: uuid.UUID | None = None

    def add(self, counts: WriteCounts, read: int, entity: str | None = None) -> None:
        self.read += read
        self.written += counts.written
        self.unchanged += counts.unchanged
        if entity is not None:
            row = self.by_entity.setdefault(entity, {"read": 0, "written": 0, "unchanged": 0})
            row["read"] += read
            row["written"] += counts.written
            row["unchanged"] += counts.unchanged


@asynccontextmanager
async def record_run(
    engine: AsyncEngine, tenant_id: str, source: str, job_type: str
) -> AsyncIterator[RunCounts]:
    """Insert a 'running' row, yield the counters, then close the row as success or failed."""
    if job_type not in JOB_TYPES:
        raise ValueError(f"unknown job type {job_type!r}")
    counts = RunCounts()

    async def start(session: AsyncSession) -> uuid.UUID:
        result = await session.execute(
            insert(SyncRun)
            .values(tenant_id=tenant_id, source=source, job_type=job_type)
            .returning(SyncRun.id)
        )
        return result.scalar_one()

    run_id = await run_job(engine, tenant_id, start)
    counts.run_id = run_id
    error: str | None = None
    alert = False
    try:
        yield counts
    except BaseException as exc:
        error = error_class(exc)
        alert = isinstance(exc, Exception)  # a cancel at shutdown is not a failure to report
        raise
    finally:
        values = {
            "ended_at": func.now(),
            "records_read": counts.read,
            "records_written": counts.written,
            "records_unchanged": counts.unchanged,
            "counts": counts.by_entity,
            "status": "failed" if error else "success",
            "error": error,
        }

        async def finish(session: AsyncSession) -> None:
            await session.execute(update(SyncRun).where(SyncRun.id == run_id).values(**values))

        try:
            await run_job(engine, tenant_id, finish)
        except Exception as finish_error:
            # Keep the job's own error; a failed close must not replace it.
            logger.error("sync_run_close_failed", error_type=type(finish_error).__name__)
            if error is None:
                raise
        if alert and error:
            await notify_failed_sync(engine, tenant_id, source, error)
