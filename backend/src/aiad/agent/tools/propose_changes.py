"""The propose_changes tool: validate a change set, then pause the graph for approval (REQ-042).

The tool never writes to `app`. `interrupt()` saves the pending proposal in the checkpoint, so it
survives an API restart (REQ-040). The server fixes the user; the loader gives only a dashboard
that the user owns. On resume the graph gets the user's decision; the API applies an approved
proposal (REQ-043), not this tool.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import NAMESPACE_URL, UUID, uuid5

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, ToolException, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import interrupt
from pydantic import ValidationError

from aiad.dashboards.changeset import (
    MAX_AI_QUERIES,
    ChangeSet,
    Current,
    UnknownWidgetError,
    changes_hash,
    plan,
    state_hash,
)
from aiad.metrics.compiler import CompileError, check_spec

TOOL_NAME = "propose_changes"
ONE_PER_TURN = (
    "Only one proposal per turn is allowed. Put all steps into one change set. "
    "The user can ask for more changes in a new message."
)
UNKNOWN_DASHBOARD = (
    "Unknown dashboard: the user does not own it. Call read_dashboards for the dashboards of"
    " the user."
)
# Results of a proposal call that a new message of the user closed (the call stays in the thread).
ENDED = (
    "The user sent a new message and did not decide this proposal. The proposal is closed and"
    " nothing changed. To change the draft, send one new and complete change set."
)
APPLIED = "The user applied this proposal. The dashboard has these changes now."
DISCARDED = "The user discarded this proposal. Nothing changed."
TOO_MANY_AI_QUERIES = (
    f"A dashboard holds at most {MAX_AI_QUERIES} widgets on an AI query. Use a metric where one"
    " fits, or remove such a widget in the same change set."
)


@dataclass(frozen=True)
class Board:
    """A dashboard that the user owns, as it is now."""

    title: str
    widgets: list[Current]


# Reads a dashboard of the user; None when the user does not own it or it does not exist.
BoardLoader = Callable[[UUID], Awaitable[Board | None]]
# True when the user already decided the proposal with this ID.
DecidedCheck = Callable[[UUID], Awaitable[bool]]
# The decision on a proposal: "approved" or "rejected"; None while nobody decided it.
DecisionLookup = Callable[[UUID], Awaitable[str | None]]
# Why the SQL cannot be the AI query of a widget of the given type; None when it can. It runs
# the query one time with the access of the user.
SqlProblem = Callable[[str, str], Awaitable[str | None]]


def proposal_id(tool_call_id: str, changes: ChangeSet) -> UUID:
    """The ID of the proposal of one tool call. It does not depend on the dashboard state, so the
    run that resumes after Apply gets the same ID."""
    return uuid5(NAMESPACE_URL, f"{tool_call_id}:{changes_hash(changes, '')}")


def call_changes(args: Any) -> ChangeSet | None:
    """The change set of the arguments of a propose_changes call; None when they are not valid."""
    try:
        return ChangeSet.model_validate(
            {
                "dashboard_id": args.get("dashboard_id"),
                "new_title": args.get("new_title"),
                "steps": args.get("steps"),
            }
        )
    except (AttributeError, ValidationError):
        return None


def make_close_call(decision: DecisionLookup) -> Callable[[Any], Awaitable[str | None]]:
    """The guard hook for a proposal that got no result because the user sent a new message.

    The call and its change set stay in the thread with a result that says what happened, so the
    model can change its draft and does not start from nothing.
    """

    async def close(call: Any) -> str | None:
        changes = call_changes(call["args"]) if call["name"] == TOOL_NAME else None
        if changes is None:
            return None
        decided = await decision(proposal_id(call["id"], changes))
        return {"approved": APPLIED, "rejected": DISCARDED}.get(decided or "", ENDED)

    return close


def _turn_has_proposal(messages: list[AnyMessage], call_id: str) -> bool:
    """True when an earlier propose_changes call of this turn counts as its proposal.

    A call counts when it has no result yet (paused) or its result is not an error. A call the
    tool rejected does not count, so the model can correct it (ADR-006, 2026-12-07). Read from
    the thread, not a counter: the tool re-runs on resume, also in another process.
    """
    start = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    failed = {
        m.tool_call_id
        for m in messages[start + 1 :]
        if isinstance(m, ToolMessage) and m.status == "error"
    }
    for message in messages[start + 1 :]:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["id"] == call_id:
                    return False
                if call["name"] == TOOL_NAME and call["id"] not in failed:
                    return True
    return False


def _query_problems(changes: ChangeSet) -> list[str]:
    """The metric queries that the query compiler refuses or that do not fit the widget type, so
    the model can correct all of them in one call. A dataset query needs its dataset and is
    checked when the widget loads."""
    problems: list[str] = []
    for index, step in enumerate(changes.steps):
        spec = getattr(step, "spec", None)
        if spec is None:
            continue
        try:
            check_spec(spec)
        except CompileError as error:
            problems.append(f"steps.{index}.spec.query: {error}")
    return problems


async def _sql_problems(changes: ChangeSet, sql_problem: SqlProblem) -> list[str]:
    """The AI queries that the SQL checks or the database refuse, one text for each."""
    problems: list[str] = []
    for index, step in enumerate(changes.steps):
        if step.op not in ("add", "change") or step.sql is None:
            continue
        if (found := await sql_problem(step.sql, step.spec.type)) is not None:
            problems.append(f"steps.{index}.sql: {found}")
    return problems


def make_propose_changes(
    *, user_id: str, load_board: BoardLoader, is_decided: DecidedCheck, sql_problem: SqlProblem
) -> BaseTool:
    @tool
    async def propose_changes(
        steps: list[dict[str, Any]],
        tool_call_id: Annotated[str, InjectedToolCallId],
        state: Annotated[dict[str, Any], InjectedState],
        dashboard_id: str | None = None,
        new_title: str | None = None,
    ) -> str:
        """Propose changes to one dashboard of the user, or a new dashboard, for the user to
        approve. Nothing is saved until the user approves; the result tells whether the user
        approved or rejected.

        Set dashboard_id (from read_dashboards) to change a dashboard, or new_title to create
        one. Put every step into one call. A step is one of:
        {"op": "add", "spec": <widget spec>}
        {"op": "change", "widget_id": "<id>", "spec": <the full new widget spec>}
        {"op": "remove", "widget_id": "<id>"}
        {"op": "move", "widget_id": "<id>", "x": 0-11, "y": 0 or more, "w": 1-12, "h": 1-24}
        A widget spec: {"spec_version": 1, "type": "kpi" | "line" | "bar" | "area" | "donut" |
        "table", "title": "...", "query": {"metric": "...", "dimensions": [at most one],
        "filters": {"<dimension>": "<id>" or ["<id>"]}, "time_range": "YYYY-MM" or
        "YYYY-MM/YYYY-MM"},
        "layout": {"w": 1-12, "h": 1-24}}. The metrics: hours and billable_ratio (dimension
        person, team, client or project, or none), absence_days (dimension person or team, or
        none). The other metrics show the state of now and take no filter and no time_range:
        pipeline, open_deals, open_deal_value and deals_by_status (dimension stage or person,
        or none), open_tasks, overdue_tasks and task_status (dimension project or none),
        notion_projects (dimension client or status, or none), delivery_health (dimension
        project or none), project_overview (always with the dimension project: one row for
        each AIAD project with the figures of its linked MOCO, Jira and Asana projects). A kpi
        takes no dimension. A widget without time_range follows the date filter of the
        dashboard. For an uploaded dataset use "query": {"dataset": "<dataset ID>"} alone. The
        grid has 12 columns; added widgets fill rows in the order of the steps. Keep the layout
        of a widget that you change, unless the user asks for another size.

        The chart types: a line shows a trend. An area is a line with a filled area; with two
        or more series it is a stack, so use it only when the series add up to one total. A
        bar compares things. A bar with two or more series takes "options": {"stacked": true}
        when the series add up to one total, and "options": {"horizontal": true} when the
        names are long. A donut shows the parts of one total; with more than 6 parts, the
        smallest show as one part "Other". Use a donut only when the user asks for shares, and
        only for values that add up, never for a ratio. On a metric, a donut needs one dimension
        and a metric whose rows add up to one total: hours, absence_days, pipeline, open_deals,
        open_deal_value or notion_projects. A donut of absence_days takes the dimension person
        only: a person of two teams counts in each team, so the teams do not add up.

        When no metric gives the figure, a widget can use an AI query: set "query":
        {"ai_query": true} alone in the spec, and add "sql": "<one SELECT on the curated views>"
        to its add or change step. Test the SELECT with run_curated_sql first. A kpi needs one
        row with one number column. A line, bar or area needs a label column, then one number
        column for each series. A donut needs a label column, then one number column. A table
        takes any columns. Such a widget shows at most 500 rows, the filters of the dashboard
        do not change it, and it has the mark "AI query, not an approved metric". A dashboard
        holds at most 6 of them. Use a metric when one fits.
        """
        if _turn_has_proposal(state["messages"], tool_call_id):
            raise ToolException(ONE_PER_TURN)
        try:
            changes = ChangeSet.model_validate(
                {"dashboard_id": dashboard_id, "new_title": new_title, "steps": steps}
            )
        except ValidationError as error:
            # Plain messages (no input echo) let the model correct every problem in one call.
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()
            )
            raise ToolException(f"Invalid change set: {problems}") from error

        if refused := _query_problems(changes):
            raise ToolException(f"Invalid change set: {'; '.join(refused)}")

        pid = proposal_id(tool_call_id, changes)
        proposal: dict[str, Any] = {"id": str(pid)}
        # The tool re-runs from the top on resume. After Apply the dashboard differs from the
        # proposal, so a decided proposal skips the checks against the dashboard.
        if not await is_decided(pid):
            board = Board(changes.new_title or "", [])
            if changes.dashboard_id is not None:
                found = await load_board(changes.dashboard_id)
                if found is None:
                    raise ToolException(UNKNOWN_DASHBOARD)
                board = found
            try:
                planned = plan(board.widgets, changes)
            except UnknownWidgetError as error:
                raise ToolException(f"Unknown widget: {error}.") from error
            if sum(w.sql is not None for w in planned.widgets) > MAX_AI_QUERIES:
                raise ToolException(TOO_MANY_AI_QUERIES)
            if refused := await _sql_problems(changes, sql_problem):
                raise ToolException(f"Invalid change set: {'; '.join(refused)}")
            base = state_hash(board.widgets)
            targets = {str(step.widget_id) for step in changes.steps if step.op != "add"}
            proposal = {
                "id": str(pid),
                "user_id": user_id,
                "changes": changes.model_dump(mode="json"),
                "base": base,
                "hash": changes_hash(changes, base),
                "dashboard_title": board.title,
                # The specs that the steps replace, remove or move, for the card in the chat.
                "current": {str(w.id): w.spec for w in board.widgets if str(w.id) in targets},
            }
        decision = interrupt({"proposal": proposal})
        approved = isinstance(decision, dict) and decision.get("approved") is True
        return json.dumps(
            {"proposal_id": str(pid), "status": "approved" if approved else "rejected"}
        )

    # ToolException text goes back to the model as the tool result, so it can fix the call.
    propose_changes.handle_tool_error = True
    return propose_changes
