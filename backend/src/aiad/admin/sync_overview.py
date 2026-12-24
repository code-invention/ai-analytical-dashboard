"""Data sources overview: card data per source and the run history (AIAD-201, REQ-088, REQ-058).

The API says `teamos` where the database says `notion`. A response holds counts, times and fixed
messages only: no record value, no source ID and no error text (REQ-053, REQ-070).
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.admin.access_messages import SOURCES, run_failure
from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.model.sync import ConnectorCredential, SyncRun
from aiad.sync.backfill import BACKFILL
from aiad.sync.http import SOURCE_HOSTS
from aiad.tenancy.deps import TenantSession

API_TO_INTERNAL = {"teamos": "notion"}
OFFERED_SOURCES = tuple(SOURCE_HOSTS)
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


async def _signed_in_sources(session: AsyncSession, tenant: str) -> dict[str, bool]:
    """Each source with a stored access, and whether the access comes from a sign-in (OAuth)."""
    rows = await session.execute(
        select(ConnectorCredential.source, ConnectorCredential.kind).where(
            ConnectorCredential.tenant_id == tenant
        )
    )
    return {source: kind == "oauth" for source, kind in rows.all()}


def run_json(run: SyncRun, *, signed_in: bool = False) -> dict[str, Any]:
    """The result fields of one run; the failure class and message only for a failed run."""
    api = INTERNAL_TO_API.get(run.source, run.source)
    failure = (
        run_failure(api, run.error, signed_in=signed_in) if run.status == "failed" else (None, None)
    )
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
    open_job: tuple[str, datetime] | None, backfill: SyncRun | None, *, signed_in: bool
) -> dict[str, Any]:
    state: dict[str, Any] = {
        "state": "none",
        "runAfter": None,
        "endedAt": None,
        "counts": {},
        "message": None,
    }
    if open_job is not None:
        status, run_after = open_job
        state.update(state="running" if status == "running" else "scheduled")
        state["runAfter"] = _iso(run_after)
    elif backfill is not None and backfill.ended_at is not None:
        state.update(state="succeeded" if backfill.status == "success" else "failed")
        state["endedAt"] = _iso(backfill.ended_at)
        state["counts"] = _entity_counts(backfill)
        # A later run of another kind can succeed (the nightly reconcile), so the card takes the
        # cause of the failed first import from here, not from `lastRun` (AIAD-527).
        state["message"] = run_json(backfill, signed_in=signed_in)["message"]
    return state


async def _newest(
    session: AsyncSession, tenant: str, order: Any, *where: Any
) -> dict[str, SyncRun]:
    """The newest run per source by `order`; the index on (tenant, source, started_at) serves it."""
    query = (
        select(SyncRun)
        .where(SyncRun.tenant_id == tenant, *where)
        .distinct(SyncRun.source)
        .order_by(SyncRun.source, order.desc(), SyncRun.id.desc())
    )
    return {run.source: run for run in (await session.execute(query)).scalars()}


async def source_overview(session: AsyncSession, tenant: str) -> dict[str, dict[str, Any]]:
    """The card data of every source, by internal source name."""
    with_access = await _signed_in_sources(session, tenant)
    newest = await _newest(session, tenant, SyncRun.started_at)
    finished_by_source = await _newest(
        session, tenant, SyncRun.ended_at, SyncRun.ended_at.is_not(None)
    )
    backfills = await _newest(
        session,
        tenant,
        SyncRun.ended_at,
        SyncRun.ended_at.is_not(None),
        SyncRun.job_type == "backfill",
    )
    success_rows = await session.execute(
        select(SyncRun.source, func.max(SyncRun.ended_at))
        .where(SyncRun.tenant_id == tenant, SyncRun.status == "success")
        .group_by(SyncRun.source)
    )
    last_success = {source: ended for source, ended in success_rows.all()}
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
    for source in OFFERED_SOURCES:
        last, finished = newest.get(source), finished_by_source.get(source)
        if source not in with_access:
            status = "not_connected"
        elif finished is not None and finished.status == "failed":
            status = "sync_failed"
        else:
            status = "connected"
        signed_in = with_access.get(source, False)
        last_run = run_json(last, signed_in=signed_in) if last else None
        if last_run and status == "sync_failed" and finished is not None:
            # A retry may be running: the card still names the cause of the failed run.
            failed = run_json(finished, signed_in=signed_in)
            last_run["failureClass"], last_run["message"] = (
                failed["failureClass"],
                failed["message"],
            )
        result[source] = {
            "status": status,
            "lastSuccessAt": _iso(last_success.get(source)),
            "lastRun": last_run,
            "counts": counts.get(source, {}),
            "firstImport": _first_import(
                jobs.get(source), backfills.get(source), signed_in=signed_in
            ),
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
    signed_in = await _signed_in_sources(session, context.tenant_id)
    return [
        {
            "id": str(run.id),
            "source": INTERNAL_TO_API.get(run.source, run.source),
            **run_json(run, signed_in=signed_in.get(run.source, False)),
            "recordsRead": run.records_read,
            "recordsWritten": run.records_written,
            "recordsUnchanged": run.records_unchanged,
        }
        for run in rows
    ]
