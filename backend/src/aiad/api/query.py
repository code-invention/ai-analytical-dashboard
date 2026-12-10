"""Batch widget query endpoint (AIAD-147, REQ-024, REQ-027, REQ-036, REQ-071).

Management only. Each query compiles to parameterised SQL on `curated` and runs in the user's
RLS context. The ETag covers the tenant, the request, the last sync time and the metric
definition status, so a repeat with `If-None-Match` skips the queries.

The draft label comes from an API-side lookup of `app.metric_definition`, run as `aiad_app`
with the Management role. `aiad_ai` never reads definitions: AI answers (AIAD-15x) call this
lookup from the API process and pass the label on.
"""

import hashlib
import json
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards.spec import WidgetQuery
from aiad.metrics import definitions, drilldown, table_page
from aiad.metrics.compiler import METRICS, Compiled, CompileError, GlobalFilters, compile_query
from aiad.metrics.csv_export import to_csv
from aiad.metrics.table_rules import filter_rows, sort_rows
from aiad.tenancy.deps import TenantSession
from aiad.uploads.datasets import Dataset, get_dataset

router = APIRouter(prefix="/api/query", tags=["query"])

# RLS limits sync_run to Admin and Management of the tenant; the filter repeats it.
_SYNCS = text(
    "SELECT source, max(ended_at) FILTER (WHERE status = 'success') AS last_success"
    " FROM app.sync_run WHERE tenant_id = :tenant_id GROUP BY source"
)
# The aggregates are rebuilt by `aggregate.refresh` jobs, also without a sync (identity
# overrides, people merges), so the ETag follows the last finished job and any open one.
_AGGREGATES = text(
    "SELECT max(finished_at) FILTER (WHERE status = 'done') AS last_done,"
    " count(*) FILTER (WHERE status IN ('queued', 'running')) AS open_jobs"
    " FROM app.job WHERE tenant_id = :tenant_id AND kind = 'aggregate.refresh'"
)


_NO_DATASET = "A dataset query cannot be exported or drilled down."


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SortBody(_Strict):
    column: str = Field(min_length=1, max_length=64)
    direction: Literal["asc", "desc"] = "asc"


class TablePage(_Strict):
    """One page of a table result, sorted and filtered on the server (AIAD-437)."""

    page: int = Field(ge=1, le=table_page.MAX_PAGE)
    pageSize: int = Field(ge=10, le=100)  # noqa: N815
    sort: SortBody | None = None
    filter: str = Field(default="", max_length=200)


class QueryItem(_Strict):
    widgetId: str = Field(min_length=1, max_length=64)  # noqa: N815
    query: WidgetQuery
    table: TablePage | None = None


class GlobalFiltersBody(_Strict):
    dateFrom: date | None = None  # noqa: N815
    dateTo: date | None = None  # noqa: N815
    clientIds: list[UUID] = Field(default_factory=list, max_length=100)  # noqa: N815


class QueryBatch(_Strict):
    items: list[QueryItem] = Field(min_length=1, max_length=50)
    globalFilters: GlobalFiltersBody = Field(default_factory=GlobalFiltersBody)  # noqa: N815


def _etag(tenant_id: str, batch: QueryBatch, state: dict[str, Any]) -> str:
    body = json.dumps(
        [tenant_id, batch.model_dump(mode="json"), state], sort_keys=True, default=str
    )
    return '"' + hashlib.sha256(body.encode()).hexdigest()[:32] + '"'


def _matches(header: str | None, etag: str) -> bool:
    return header is not None and any(t.strip() in (etag, "*") for t in header.split(","))


@router.post("", response_model=None)
async def run_queries(
    batch: QueryBatch,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
    if_none_match: Annotated[str | None, Header()] = None,
) -> Response:
    g = batch.globalFilters
    filters = GlobalFilters(g.dateFrom, g.dateTo, tuple(g.clientIds))
    compiled: list[Compiled] = []
    datasets: dict[str, Dataset | None] = {}
    for n, item in enumerate(batch.items):
        wanted = item.query.dataset
        if wanted is not None and wanted not in datasets:
            datasets[wanted] = await get_dataset(session, context.tenant_id, wanted)
        found = datasets.get(wanted) if wanted is not None else None
        if wanted is not None and found is None:
            return problem(
                422, "Query not allowed", f"items[{n}]: unknown dataset", request.url.path
            )
        try:
            columns = None if found is None else found.columns
            query = item.query
            if found is not None:  # the database ID: the canonical form that CAST accepts
                query = query.model_copy(update={"dataset": found.id})
            compiled.append(
                compile_query(
                    query,
                    context.tenant_id,
                    filters,
                    with_compare=True,
                    dataset_columns=columns,
                )
            )
        except CompileError as error:
            return problem(422, "Query not allowed", f"items[{n}]: {error}", request.url.path)
        sort = item.table.sort if item.table else None
        if sort is not None and sort.column not in [col["name"] for col in compiled[n].columns]:
            return problem(
                422, "Sort not allowed", f"items[{n}]: unknown sort column.", request.url.path
            )

    tenant = {"tenant_id": context.tenant_id}
    syncs = {r.source: r.last_success for r in await session.execute(_SYNCS, tenant)}
    refresh = (await session.execute(_AGGREGATES, tenant)).one()
    versions = await definitions.list_versions(session, context.tenant_id, None)
    summaries: dict[str, dict[str, object]] = {}
    for c in compiled:
        if c.dataset is not None:
            continue
        key = METRICS[c.metric].definition_key
        by_key = [v for v in versions if v.key == key]
        summaries[c.metric] = definitions.summarize(key or c.metric, by_key if key else [])
    state = {
        "sync": {
            s: syncs.get(s)
            for c in compiled
            if c.dataset is None
            for s in METRICS[c.metric].sources
        },
        "datasets": {k: v.uploaded_at for k, v in datasets.items() if v is not None},
        "aggregates": [refresh.last_done, refresh.open_jobs],
        "defs": {m: [s["version"], s["definition_status"]] for m, s in summaries.items()},
    }
    etag = _etag(context.tenant_id, batch, state)
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if _matches(if_none_match, etag):
        return Response(status_code=304, headers=headers)

    by_id = {d.id: d for d in datasets.values() if d is not None}
    results = []
    for item, c in zip(batch.items, compiled, strict=True):
        names = [col["name"] for col in c.columns]
        t = item.table
        if t is None:
            paged = table_page.build(c.sql, c.params, names)
        else:
            order = (t.sort.column, t.sort.direction) if t.sort else None
            paged = table_page.build(
                c.sql,
                c.params,
                names,
                page=t.page,
                page_size=t.pageSize,
                sort=order,
                needle=t.filter,
            )
        total, rows = table_page.split((await session.execute(paged.statement, paged.params)).all())
        if c.dataset is not None and (found := by_id.get(c.dataset)) is not None:
            results.append(_dataset_result(item.widgetId, c, rows, total, t is None, found))
            continue
        summary = summaries[c.metric]
        compare_rows = None
        if c.compare is not None:
            compared = await session.execute(text(c.compare.sql), c.compare.params)
            compare_rows = jsonable_encoder([list(r) for r in compared.all()])
        results.append(
            {
                "widgetId": item.widgetId,
                "columns": c.columns,
                "rows": jsonable_encoder(rows),
                "totalRows": total,
                "compareRows": compare_rows,
                "truncated": t is None and total > len(rows),
                "freshness": [
                    {
                        "source": s,
                        "lastSuccessAt": syncs[s].isoformat() if syncs.get(s) else None,
                        "status": "ok" if syncs.get(s) else "not_connected",
                    }
                    for s in METRICS[c.metric].sources
                ],
                "metricVersion": summary["version"],
                "draftDefinition": summary["definition_status"] != definitions.APPROVED,
                "filterNotes": c.notes,
            }
        )
    return JSONResponse({"results": results}, headers=headers)


def _dataset_result(
    widget_id: str, c: Compiled, rows: Sequence[Any], total: int, unpaged: bool, dataset: Dataset
) -> dict[str, Any]:
    """The upload date is the freshness of a dataset (REQ-049); it has no metric definition."""
    return {
        "widgetId": widget_id,
        "columns": c.columns,
        "rows": jsonable_encoder(rows),
        "totalRows": total,
        "truncated": unpaged and total > len(rows),
        "freshness": [
            {
                "source": dataset.name,
                "lastSuccessAt": dataset.uploaded_at.isoformat(),
                "status": "ok",
            }
        ],
        "metricVersion": None,
        "draftDefinition": False,
        "filterNotes": c.notes,
    }


class ExportBody(_Strict):
    query: WidgetQuery
    globalFilters: GlobalFiltersBody = Field(default_factory=GlobalFiltersBody)  # noqa: N815
    tableFilter: str = Field(default="", max_length=200)  # noqa: N815
    sort: SortBody | None = None


@router.post("/export", response_model=None)
async def export_csv(
    body: ExportBody, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    """All rows of the widget query with the global and table filters, in the table's order."""
    if body.query.dataset is not None:
        return problem(422, "Export not allowed", _NO_DATASET, request.url.path)
    g = body.globalFilters
    filters = GlobalFilters(g.dateFrom, g.dateTo, tuple(g.clientIds))
    try:
        c = compile_query(body.query, context.tenant_id, filters)
    except CompileError as error:
        return problem(422, "Query not allowed", str(error), request.url.path)
    names = [col["name"] for col in c.columns]
    if body.sort is not None and body.sort.column not in names:
        return problem(422, "Sort not allowed", "Unknown sort column.", request.url.path)

    result = await session.execute(text(c.sql), c.params)
    rows = jsonable_encoder([list(r) for r in result.all()])
    rows = filter_rows(rows, body.tableFilter)
    if body.sort is not None:
        rows = sort_rows(rows, names.index(body.sort.column), body.sort.direction)
    headers = {
        "Content-Disposition": 'attachment; filename="export.csv"',
        "Cache-Control": "no-store",
    }
    return Response(to_csv(names, rows), media_type="text/csv", headers=headers)


class DrilldownBody(_Strict):
    query: WidgetQuery
    selected: UUID | None = None
    globalFilters: GlobalFiltersBody = Field(default_factory=GlobalFiltersBody)  # noqa: N815


@router.post("/drilldown", response_model=None)
async def drill_down(
    body: DrilldownBody, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    """The records behind a widget value: the dimension value selected, with the widget filters."""
    if body.query.dataset is not None:
        return problem(422, "Drill-down not allowed", _NO_DATASET, request.url.path)
    g = body.globalFilters
    filters = GlobalFilters(g.dateFrom, g.dateTo, tuple(g.clientIds))
    selected = str(body.selected) if body.selected else None
    try:
        drill = drilldown.build(body.query, context.tenant_id, filters, selected)
    except CompileError as error:
        return problem(422, "Drill-down not allowed", str(error), request.url.path)
    rows = [list(r) for r in (await session.execute(text(drill.sql), drill.params)).all()]
    limit = int(drill.params["limit"]) - 1
    return JSONResponse(
        {
            "columns": drill.columns,
            "rows": jsonable_encoder(rows[:limit]),
            "truncated": len(rows) > limit,
            "rowLimit": limit,
            "filterNotes": drill.notes,
        },
        headers={"Cache-Control": "no-store"},
    )
