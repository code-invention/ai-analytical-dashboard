"""Data sources overview: card data per source and the run history (AIAD-201, REQ-088, REQ-058).

The API says `teamos` where the database says `notion`. A response holds counts, times and fixed
messages only: no record value, no source ID and no error text (REQ-053, REQ-070).
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.admin.access_messages import SOURCES, run_failure
from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.model.sync import ConnectorCredential, SyncRun
from aiad.sync.backfill import BACKFILL
from aiad.sync.http import SOURCE_HOSTS
from aiad.tenancy.deps import TenantSession

API_TO_INTERNAL = {"teamos": "notion"}
INTERNAL_TO_API = {v: k for k, v in API_TO_INTERNAL.items()}

router = APIRouter(prefix="/api/admin/sync-runs", tags=["admin-connectors"])

_COUNTS = text("SELECT out_source, out_entity, out_n FROM core.admin_source_counts()")
# A queued job waits (`scheduled`); a leased job runs. Other statuses are history.
_OPEN_BACKFILLS = text(
    "SELECT payload->>'source', status, run_after FROM app.job"
    " WHERE kind = :kind AND status IN ('queued', 'running') AND tenant_id = :t"
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def run_json(run: SyncRun) -> dict[str, Any]:
    """The result fields of one run; the failure class and message only for a failed run."""
    api = INTERNAL_TO_API.get(run.source, run.source)
    failure = run_failure(api, run.error) if run.status == "failed" else (None, None)
    duration = int((run.ended_at - run.started_at).total_seconds() * 1000) if run.ended_at else None
    return {
        "kind": run.job_type,
        "status": run.status,
        "startedAt": _iso(run.started_at),
        "endedAt": _iso(run.ended_at),
        "durationMs": duration,
        "failureClass": failure[0],
        "message": failure[1],
    }


def _entity_counts(run: SyncRun) -> dict[str, int]:
    return {
        entity: int(values.get("read", 0))
        for entity, values in (run.counts or {}).items()
        if isinstance(values, dict)
    }


def _first_import(
    open_job: tuple[str, datetime] | None, backfill: SyncRun | None
) -> dict[str, Any]:
    state: dict[str, Any] = {"state": "none", "runAfter": None, "endedAt": None, "counts": {}}
    if open_job is not None:
        status, run_after = open_job
        state.update(state="running" if status == "running" else "scheduled")
        state["runAfter"] = _iso(run_after)
    elif backfill is not None and backfill.ended_at is not None:
        state.update(state="succeeded" if backfill.status == "success" else "failed")
        state["endedAt"] = _iso(backfill.ended_at)
        state["counts"] = _entity_counts(backfill)
    return state


async def source_overview(session: AsyncSession, tenant: str) -> dict[str, dict[str, Any]]:
    """The card data of every source, by internal source name."""
    with_access = set(
        (
            await session.execute(
                select(ConnectorCredential.source).where(ConnectorCredential.tenant_id == tenant)
            )
        ).scalars()
    )
    runs = (
        (
            await session.execute(
                select(SyncRun)
                .where(SyncRun.tenant_id == tenant)
                .order_by(SyncRun.started_at.desc(), SyncRun.id.desc())
            )
        )
        .scalars()
        .all()
    )
    counts: dict[str, dict[str, int]] = {}
    for source, entity, number in (await session.execute(_COUNTS)).all():
        counts.setdefault(source, {})[entity] = number
    jobs = {
        source: (status, run_after)
        for source, status, run_after in (
            await session.execute(_OPEN_BACKFILLS, {"kind": BACKFILL, "t": tenant})
        ).all()
    }
    result: dict[str, dict[str, Any]] = {}
    for source in SOURCE_HOSTS:
        own = [run for run in runs if run.source == source]
        finished = [run for run in own if run.ended_at is not None]
        success = [run.ended_at for run in finished if run.status == "success" and run.ended_at]
        backfills = [run for run in finished if run.job_type == "backfill"]
        newest_finished = max(
            finished, key=lambda run: run.ended_at or run.started_at, default=None
        )
        if source not in with_access:
            status = "not_connected"
        elif newest_finished is not None and newest_finished.status == "failed":
            status = "sync_failed"
        else:
            status = "connected"
        result[source] = {
            "status": status,
            "lastSuccessAt": _iso(max(success, default=None)),
            "lastRun": run_json(own[0]) if own else None,
            "counts": counts.get(source, {}),
            "firstImport": _first_import(jobs.get(source), backfills[0] if backfills else None),
        }
    return result


@router.get("", response_model=None)
async def list_sync_runs(
    request: Request,
    context: AdminContext,
    session: TenantSession,
    source: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Response | list[dict[str, Any]]:
    """The newest runs first, optionally of one source."""
    query = select(SyncRun).where(SyncRun.tenant_id == context.tenant_id)
    if source is not None:
        if source not in SOURCES:
            return problem(404, "Not found", "Unknown source.", request.url.path)
        query = query.where(SyncRun.source == API_TO_INTERNAL.get(source, source))
    rows = (
        await session.execute(
            query.order_by(SyncRun.started_at.desc(), SyncRun.id.desc()).limit(limit)
        )
    ).scalars()
    return [
        {
            "id": str(run.id),
            "source": INTERNAL_TO_API.get(run.source, run.source),
            **run_json(run),
            "recordsRead": run.records_read,
            "recordsWritten": run.records_written,
            "recordsUnchanged": run.records_unchanged,
        }
        for run in rows
    ]
