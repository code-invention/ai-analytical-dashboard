"""Agent tool `get_metric`: one approved metric with definition version and freshness.

REQ-037, REQ-036, REQ-019 (ADR-006). The query comes from the widget query compiler, so the
agent can ask for no metric, dimension or filter the dashboards cannot. The rows are read as
`aiad_ai` inside the caller's tenant transaction, so RLS decides which rows exist. No argument
names a tenant or a user: the server fixes both when it builds the tool.

`aiad_ai` cannot read `app.metric_definition` or `app.sync_run`; the version and freshness
lookups run first, as `aiad_app` with the user's roles.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.api.freshness import _SOURCES, classify
from aiad.dashboards.spec import WidgetQuery
from aiad.metrics import definitions
from aiad.metrics.compiler import METRICS, CompileError, compile_query

OpenSession = Callable[[], AbstractAsyncContextManager[AsyncSession]]

DESCRIPTION = (
    "Read one approved metric (hours, billable_ratio) per month, optionally grouped by one"
    " dimension (person, team, client, project) and limited by dimension ids (when the user gives a"
    " name, get the id from resolve_entity first). Returns the rows,"
    " the definition version and status (a draft definition must be labelled as such) and the"
    " freshness of each source. period is YYYY-MM or YYYY-MM/YYYY-MM."
)


class GetMetricInput(BaseModel):
    metric: str = Field(description="Metric name, for example billable_ratio")
    dimensions: list[str] = Field(default_factory=list, description="At most one dimension")
    period: str | None = Field(default=None, description="YYYY-MM or YYYY-MM/YYYY-MM")
    filters: dict[str, Any] = Field(
        default_factory=dict, description="Dimension name to one id or a list of ids"
    )


async def _freshness(
    session: AsyncSession, tenant_id: str, sources: tuple[str, ...], now: datetime
) -> list[dict[str, Any]]:
    rows = {
        r.source: r
        for r in await session.execute(_SOURCES, {"tenant_id": tenant_id})
        if r.source in sources
    }
    result = []
    for source in sources:
        row = rows.get(source)
        status, message = (
            classify(row.last_success, row.last_status, now)
            if row
            else ("not_connected", "The source is not connected.")
        )
        last = row.last_success.isoformat() if row and row.last_success else None
        result.append(
            {"source": source, "lastSuccessAt": last, "status": status, "message": message}
        )
    return result


async def get_metric(
    session: AsyncSession,
    tenant_id: str,
    metric: str,
    dimensions: list[str] | None = None,
    period: str | None = None,
    filters: dict[str, Any] | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Run the query in the session's tenant; a refused query returns `{"error": ...}`."""
    try:
        query = WidgetQuery(
            metric=metric,
            dimensions=dimensions or [],
            time_range=period,
            filters=filters or {},
        )
        compiled = compile_query(query, tenant_id)
    except (ValidationError, CompileError) as error:
        return {"error": f"Query not allowed: {error}"}

    definition = METRICS[compiled.metric]
    key = definition.definition_key
    versions = await definitions.list_versions(session, tenant_id, key) if key else []
    summary = definitions.summarize(key or compiled.metric, versions)
    freshness = await _freshness(session, tenant_id, definition.sources, now or datetime.now(UTC))

    # The savepoint undoes the role switch if the query fails and the caller keeps the session.
    async with session.begin_nested():
        await session.execute(text("SET LOCAL ROLE aiad_ai"))
        rows = (await session.execute(text(compiled.sql), compiled.params)).all()
        await session.execute(text("RESET ROLE"))
    return {
        "metric": compiled.metric,
        "columns": compiled.columns,
        "rows": jsonable_encoder([list(r) for r in rows]),
        "definitionVersion": summary["version"],
        "definitionStatus": summary["definition_status"],
        "draftDefinition": summary["definition_status"] != definitions.APPROVED,
        "freshness": freshness,
        "filterNotes": compiled.notes,
    }


def build_get_metric_tool(
    open_session: OpenSession, tenant_id: str, clock: Callable[[], datetime] | None = None
) -> BaseTool:
    """The tool for one turn; `open_session` yields a session with the user's tenant context."""

    async def run(
        metric: str,
        dimensions: list[str] | None = None,
        period: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with open_session() as session:
            return await get_metric(
                session,
                tenant_id,
                metric,
                dimensions,
                period,
                filters,
                now=clock() if clock else None,
            )

    return StructuredTool.from_function(
        coroutine=run, name="get_metric", description=DESCRIPTION, args_schema=GetMetricInput
    )
