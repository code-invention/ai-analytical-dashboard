"""The show_chart tool: put one chart or table under the answer (REQ-035).

The tool checks the widget the way propose_changes checks an added widget, and returns it. The
stream sends it to the Chat page as a `widget` event. Nothing is saved in `app`: the result of
the call in the thread is the record of the chart. The history, the rows of a chart on an AI
query and "Add to dashboard" read the chart from that record, so the browser names a chart and
never sends a spec or SQL.
"""

import json
from collections.abc import Sequence
from typing import Annotated, Any

from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, ToolException, tool
from pydantic import ValidationError

from aiad.agent.data_blocks import block_bodies
from aiad.agent.tools.propose_changes import SqlProblem
from aiad.dashboards.changeset import AddStep
from aiad.metrics.compiler import CompileError, compile_query

TOOL_NAME = "show_chart"


def chart_of(value: Any) -> AddStep | None:
    """The chart in the arguments or the result of a show_chart call; None when not valid."""
    try:
        return AddStep.model_validate(
            {"op": "add", "spec": value.get("spec"), "sql": value.get("sql")}
        )
    except (AttributeError, ValidationError):
        return None


def payload(chart_id: str, chart: AddStep) -> dict[str, Any]:
    """The chart for the Chat page. The SQL of an AI query is there to show it to the user."""
    return {"id": chart_id, "spec": chart.spec.model_dump(mode="json"), "sql": chart.sql}


def charts(messages: Sequence[AnyMessage]) -> dict[str, AddStep]:
    """The charts that a thread shows, by ID (the ID of the tool call).

    Read from the results of the tool, not from the calls: a call that the tool or the guard
    refused, or that did not run, has no chart.
    """
    found: dict[str, AddStep] = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name != TOOL_NAME:
            continue
        if message.status == "error":
            continue
        for body in block_bodies(str(message.content), source=TOOL_NAME):
            widget = body.get("widget")
            if not isinstance(widget, dict) or widget.get("id") != message.tool_call_id:
                continue
            if (chart := chart_of(widget)) is not None:
                found[message.tool_call_id] = chart
    return found


def make_show_chart(*, sql_problem: SqlProblem) -> BaseTool:
    @tool
    async def show_chart(
        spec: dict[str, Any],
        tool_call_id: Annotated[str, InjectedToolCallId],
        sql: str | None = None,
    ) -> str:
        """Show one chart or table under your answer. Nothing is saved. The user can add the
        chart to a dashboard with a button.

        spec is one widget spec, as propose_changes describes it. Give it the filters and the
        time_range of the numbers in your answer. Use a metric query when a metric gives the
        figures. When none does, set "query": {"ai_query": true} alone in the spec and pass
        sql: one SELECT on the curated views that you tested with run_curated_sql. A kpi needs
        one row with one number column. A line or bar needs a label column, then one number
        column for each series. A table takes any columns. A chart on an AI query shows at most
        500 rows and has the mark "AI query, not an approved metric".
        """
        try:
            chart = AddStep.model_validate({"op": "add", "spec": spec, "sql": sql})
        except ValidationError as error:
            # Plain messages (no input echo) let the model correct every problem in one call.
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()
            )
            raise ToolException(f"Invalid chart: {problems}") from error
        if chart.spec.query.metric is not None:
            try:
                compile_query(chart.spec.query, "")  # no query runs here, so no tenant
            except CompileError as error:
                raise ToolException(f"Invalid chart: spec.query: {error}") from error
        if chart.sql is not None:
            found = await sql_problem(chart.sql, chart.spec.type)
            if found is not None:
                raise ToolException(f"Invalid chart: sql: {found}")
        return json.dumps({"shown": True, "widget": payload(tool_call_id, chart)})

    # ToolException text goes back to the model as the tool result, so it can fix the call.
    show_chart.handle_tool_error = True
    return show_chart
