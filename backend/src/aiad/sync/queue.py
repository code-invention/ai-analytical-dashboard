"""Postgres job queue with two lanes and fair rotation between tenants (REQ-012, ADR-007).

Dequeue takes the high lane first, then the tenant served longest ago within the lane
(`started_at` of its newest job). Claim, lease and result each run in their own short
transaction, so a job never holds a row lock while it runs.
"""

import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal, cast

from sqlalchemy import CursorResult, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.logging import get_request_id

Lane = Literal["high", "low"]
BACKOFF_BASE = timedelta(seconds=30)
BACKOFF_CAP = timedelta(hours=1)
_ERROR_TYPE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{0,127}")
# Same shape as the CHECK on app.job.request_id.
_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

_ENQUEUE = text(
    "INSERT INTO app.job (tenant_id, lane, kind, payload, dedupe_key, run_after, request_id)"
    " VALUES (:tenant_id, :lane, :kind, CAST(:payload AS jsonb), :dedupe_key,"
    " coalesce(CAST(:run_after AS timestamptz), now()), :request_id)"
    " ON CONFLICT (tenant_id, dedupe_key) WHERE dedupe_key IS NOT NULL"
    " AND status IN ('queued', 'running') DO NOTHING"
)
# attempts rises on every claim, so it fences a stale holder (same worker name included).
# One claim at a time: the lock makes the next claimer see the previous claim's started_at,
# so tenants alternate even with several workers. SKIP LOCKED covers every other row writer.
_LOCK = text("SELECT pg_advisory_xact_lock(hashtext('aiad.job.claim'))")
_REAP = text(
    "UPDATE app.job SET status = 'failed', locked_by = NULL, locked_until = NULL,"
    " finished_at = now(), last_error = 'LeaseExpired'"
    " WHERE status = 'running' AND locked_until < clock_timestamp() AND attempts >= max_attempts"
)
_CLAIM = text(
    """
    WITH next AS (
      SELECT j.id FROM app.job j
      WHERE j.lane = ANY(:lanes) AND j.attempts < j.max_attempts
        AND ((j.status = 'queued' AND j.run_after <= clock_timestamp())
          OR (j.status = 'running' AND j.locked_until < clock_timestamp()))
      ORDER BY (j.lane = 'high') DESC,
        (SELECT max(s.started_at) FROM app.job s
          WHERE s.tenant_id = j.tenant_id AND s.lane = j.lane) NULLS FIRST,
        j.run_after, j.id
      FOR UPDATE OF j SKIP LOCKED LIMIT 1
    )
    UPDATE app.job SET status = 'running', attempts = attempts + 1, locked_by = :worker,
      locked_until = clock_timestamp() + make_interval(secs => :lease_secs),
      started_at = clock_timestamp()
    FROM next WHERE app.job.id = next.id
    RETURNING app.job.id, tenant_id, lane, kind, payload, attempts, max_attempts, request_id
    """
)
_RENEW = text(
    "UPDATE app.job SET locked_until = clock_timestamp() + make_interval(secs => :lease_secs)"
    " WHERE id = :id AND locked_by = :worker AND attempts = :attempts AND status = 'running'"
)
_DONE = text(
    "UPDATE app.job SET status = 'done', locked_by = NULL, locked_until = NULL,"
    " finished_at = now(), last_error = NULL"
    " WHERE id = :id AND locked_by = :worker AND attempts = :attempts AND status = 'running'"
)
_RETRY = text(
    "UPDATE app.job SET status = 'queued', locked_by = NULL, locked_until = NULL,"
    " run_after = now() + make_interval(secs => :delay_secs), last_error = :error"
    " WHERE id = :id AND locked_by = :worker AND attempts = :attempts AND status = 'running'"
)
_FAIL = text(
    "UPDATE app.job SET status = 'failed', locked_by = NULL, locked_until = NULL,"
    " finished_at = now(), last_error = :error"
    " WHERE id = :id AND locked_by = :worker AND attempts = :attempts AND status = 'running'"
)


@dataclass(frozen=True)
class Job:
    id: uuid.UUID
    tenant_id: str
    lane: Lane
    kind: str
    payload: dict[str, Any]
    attempts: int
    max_attempts: int
    worker: str
    request_id: str | None = None


def backoff(attempts: int) -> timedelta:
    """Delay before attempt number attempts + 1: 30 s, 60 s, 120 s, ... capped at 1 hour."""
    return min(BACKOFF_BASE * (1 << max(attempts - 1, 0)), BACKOFF_CAP)


async def enqueue(
    session: AsyncSession,
    tenant_id: str,
    kind: str,
    lane: Lane,
    *,
    payload: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
    run_after: datetime | None = None,
) -> bool:
    """Insert a job in the caller's transaction; False when an open job has the same key.

    The session must carry the job's tenant context (RLS checks the tenant match). The job
    stores the current request ID (REQ-070), or none when it is absent or not a safe token.
    """
    request_id = get_request_id()
    result = await session.execute(
        _ENQUEUE,
        {
            "tenant_id": tenant_id,
            "lane": lane,
            "kind": kind,
            "payload": json.dumps(payload or {}),
            "dedupe_key": dedupe_key,
            "run_after": run_after,
            "request_id": request_id if request_id and _REQUEST_ID.fullmatch(request_id) else None,
        },
    )
    return cast("CursorResult[Any]", result).rowcount == 1


async def claim(
    engine: AsyncEngine, worker: str, lanes: tuple[Lane, ...], lease: timedelta
) -> Job | None:
    """Take the next due job of the given lanes and lease it; None when nothing is due."""
    async with engine.begin() as conn:
        await conn.execute(_LOCK)
        await conn.execute(_REAP)
        row = (
            (
                await conn.execute(
                    _CLAIM,
                    {"lanes": list(lanes), "worker": worker, "lease_secs": lease.total_seconds()},
                )
            )
            .mappings()
            .first()
        )
    return None if row is None else Job(worker=worker, **row)


async def renew(engine: AsyncEngine, job: Job, lease: timedelta) -> bool:
    """Extend the lease of a running job; False once another claim holds it."""
    async with engine.begin() as conn:
        result = await conn.execute(
            _RENEW,
            {
                "id": job.id,
                "worker": job.worker,
                "attempts": job.attempts,
                "lease_secs": lease.total_seconds(),
            },
        )
    return cast("CursorResult[Any]", result).rowcount == 1


async def complete(engine: AsyncEngine, job: Job) -> bool:
    """Mark the job done; False when this claim no longer holds the lease."""
    async with engine.begin() as conn:
        result = await conn.execute(
            _DONE, {"id": job.id, "worker": job.worker, "attempts": job.attempts}
        )
    return cast("CursorResult[Any]", result).rowcount == 1


async def fail(engine: AsyncEngine, job: Job, error_type: str, *, retry: bool = True) -> bool:
    """Requeue with exponential backoff, or mark failed when attempts are used up.

    `error_type` is the exception class name only: no record content in the queue (REQ-077).
    Anything else is stored as "InvalidErrorType". False when this claim no longer holds the lease.
    """
    if not _ERROR_TYPE.fullmatch(error_type):
        error_type = "InvalidErrorType"
    params: dict[str, Any] = {
        "id": job.id,
        "worker": job.worker,
        "attempts": job.attempts,
        "error": error_type,
    }
    async with engine.begin() as conn:
        if retry and job.attempts < job.max_attempts:
            params["delay_secs"] = backoff(job.attempts).total_seconds()
            result = await conn.execute(_RETRY, params)
        else:
            result = await conn.execute(_FAIL, params)
    return cast("CursorResult[Any]", result).rowcount == 1
