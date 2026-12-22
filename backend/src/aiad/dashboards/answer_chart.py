"""Add the chart of a chat answer to a dashboard of the user (REQ-035, REQ-043).

The user starts this with a button under the chart, so that click is the approval: no proposal
is necessary. The spec and the SQL come from the record of the chat thread on the server, never
from the request. The SQL of a chart on an AI query passes the SQL checks again here, as at
Apply. The write and its audit row are one transaction.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.sql_guard import SqlRejectedError
from aiad.audit.writer import safe_request_id
from aiad.dashboards import ai_query, service
from aiad.dashboards.changeset import MAX_AI_QUERIES, AddStep
from aiad.dashboards.service import Caller, InvalidInputError
from aiad.logging import get_request_id

BAD_SQL = "The query of this chart is not allowed. Ask the AI for a new chart."
TOO_MANY_AI_QUERIES = (
    f"This dashboard already holds {MAX_AI_QUERIES} widgets on an AI query. Remove one, or add"
    " the chart to another dashboard."
)


async def add_to_dashboard(
    session: AsyncSession,
    who: Caller,
    chart_id: str,
    chart: AddStep,
    *,
    dashboard_id: UUID | None,
    title: str | None,
) -> dict[str, Any]:
    """Add the chart below the widgets of an own dashboard, or to a new dashboard with `title`.

    Returns the dashboard and the new widget. Raises the errors of the dashboard service; the
    savepoint then undoes a dashboard that this call created.
    """
    if chart.sql is not None:
        try:
            ai_query.check(chart.sql)
        except SqlRejectedError as error:
            raise InvalidInputError(BAD_SQL) from error
    async with session.begin_nested():
        if dashboard_id is None:
            dashboard_id = UUID((await service.create(session, who, title or ""))["id"])
        elif chart.sql is not None:
            # Hold the dashboard before the count: no other add lands between the count
            # and the write.
            await service.hold(session, who, dashboard_id)
            _, rows = await service.own_widgets(session, who, dashboard_id)
            if sum(row.ai_sql is not None for row in rows) >= MAX_AI_QUERIES:
                raise InvalidInputError(TOO_MANY_AI_QUERIES)
        widget = await service.add_widget(
            session, who, dashboard_id, chart.spec, "ai_approved", chart.sql
        )
        await session.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, request_id, step_type,"
                " tool_name, input_summary, status) VALUES (:t, :u, :request_id, 'approval',"
                " 'show_chart', :summary, 'ok')"
            ),
            {
                "t": who.tenant_id,
                "u": who.user_id,
                "request_id": safe_request_id(get_request_id()),
                "summary": f"chart {chart_id} added to dashboard {dashboard_id}",
            },
        )
        board = await service.get(session, who, dashboard_id)
    return {"dashboardId": board["id"], "title": board["title"], "widget": widget}
