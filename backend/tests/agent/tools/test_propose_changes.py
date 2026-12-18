"""propose_changes pauses the graph with a pending change set and writes nothing (REQ-042)."""

import json
from typing import Any
from uuid import UUID

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from sqlalchemy import create_engine, text

from agent.test_graph import model
from aiad.agent.checkpointer import open_checkpointer, thread_id
from aiad.agent.graph import NOT_ALLOWED, NOT_RUN, build_graph
from aiad.agent.tools.propose_changes import (
    APPLIED,
    DISCARDED,
    ENDED,
    ONE_PER_TURN,
    TOO_MANY_AI_QUERIES,
    UNKNOWN_DASHBOARD,
    Board,
    make_close_call,
    make_propose_changes,
    proposal_id,
)
from aiad.dashboards.changeset import (
    MAX_AI_QUERIES,
    ChangeSet,
    Current,
    changes_hash,
    state_hash,
)
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

BOARD_ID = "11111111-1111-4111-8111-111111111111"
OTHER_BOARD = "22222222-2222-4222-8222-222222222222"
W1 = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
W2 = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Hours",
    "query": {"metric": "hours", "time_range": "2026-11"},
}
OLD: dict[str, Any] = {**SPEC, "title": "Old hours", "layout": {"w": 4, "h": 3}}
WIDGETS = [Current(W1, OLD, 0, 0), Current(W2, {**OLD, "title": "Other"}, 4, 0)]
ADD = {"op": "add", "spec": SPEC}
AI_SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "bar",
    "title": "Deals by stage",
    "query": {"ai_query": True},
}
SQL = "SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage"
AI_ADD = {"op": "add", "spec": AI_SPEC, "sql": SQL}


class Fakes:
    """The loaders of the tool; `decided` and `widgets` change as an Apply would change them."""

    def __init__(self) -> None:
        self.decided = False
        self.widgets = list(WIDGETS)
        self.sql_tried: list[tuple[str, str]] = []
        self.sql_refused: dict[str, str] = {}

    async def sql_problem(self, sql: str, kind: str) -> str | None:
        self.sql_tried.append((sql, kind))
        return self.sql_refused.get(sql)

    async def load_board(self, dashboard_id: UUID) -> Board | None:
        return Board("Team board", self.widgets) if str(dashboard_id) == BOARD_ID else None

    async def is_decided(self, _: UUID) -> bool:
        return self.decided


def propose(args: dict[str, Any], call_id: str = "x") -> AIMessage:
    return AIMessage("", tool_calls=[{"name": "propose_changes", "args": args, "id": call_id}])


def tool_of(f: Fakes) -> Any:
    return make_propose_changes(
        user_id="user-a",
        load_board=f.load_board,
        is_decided=f.is_decided,
        sql_problem=f.sql_problem,
    )


def graph_for(*script: AIMessage, fakes: Fakes | None = None) -> Any:
    f = fakes or Fakes()
    tool = tool_of(f)
    return build_graph(model(*script), [tool], InMemorySaver())


def config(thread: str = "t1", run: str = "first") -> Any:
    # LangGraph resumes a run that comes with the run ID of the checkpoint: a new turn has its own.
    return {"configurable": {"thread_id": thread, "run_id": run}}


def ask(text: str = "build it") -> dict[str, Any]:
    return {"messages": [HumanMessage(text)]}


def tool_results(result: dict[str, Any]) -> list[ToolMessage]:
    return [m for m in result["messages"] if isinstance(m, ToolMessage)]


@pytest.mark.req("REQ-042")
async def test_req042_a_new_dashboard_pauses_with_the_change_set() -> None:
    graph = graph_for(propose({"new_title": "Team hours", "steps": [ADD, ADD]}), AIMessage("Done."))

    result = await graph.ainvoke(ask(), config())

    proposal = result["__interrupt__"][0].value["proposal"]
    changes = ChangeSet.model_validate({"new_title": "Team hours", "steps": [ADD, ADD]})
    assert proposal["changes"] == changes.model_dump(mode="json")
    assert proposal["base"] == state_hash([])
    assert proposal["hash"] == changes_hash(changes, state_hash([]))
    call_id = result["messages"][-1].tool_calls[0]["id"]
    assert proposal["id"] == str(proposal_id(call_id, changes))
    assert (proposal["user_id"], proposal["dashboard_title"]) == ("user-a", "Team hours")
    assert proposal["current"] == {}


@pytest.mark.req("REQ-042")
async def test_req042_a_change_carries_the_state_and_the_specs_it_touches() -> None:
    steps = [{"op": "change", "widget_id": str(W1), "spec": SPEC}, ADD]
    graph = graph_for(propose({"dashboard_id": BOARD_ID, "steps": steps}), AIMessage("Done."))

    result = await graph.ainvoke(ask(), config())

    proposal = result["__interrupt__"][0].value["proposal"]
    assert proposal["base"] == state_hash(WIDGETS)
    assert proposal["dashboard_title"] == "Team board"
    assert proposal["current"] == {str(W1): OLD}


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ({"new_title": "T", "steps": [{"op": "add", "spec": {"type": "kpi"}}]}, "Invalid change"),
        ({"steps": [ADD]}, "exactly one of dashboard_id or new_title"),
        ({"dashboard_id": OTHER_BOARD, "steps": [ADD]}, UNKNOWN_DASHBOARD),
        (
            {"dashboard_id": BOARD_ID, "steps": [{"op": "remove", "widget_id": BOARD_ID}]},
            "Unknown widget",
        ),
    ],
    ids=["invalid spec", "no target", "dashboard of another user", "widget not on the dashboard"],
)
async def test_req042_a_bad_call_returns_an_error_and_no_pause(
    args: dict[str, Any], expected: str
) -> None:
    graph = graph_for(propose(args), AIMessage("Sorry."))

    result = await graph.ainvoke(ask(), config())

    assert "__interrupt__" not in result
    (message,) = tool_results(result)
    assert message.status == "error"
    assert expected in str(message.content)
    assert "user-a" not in str(message.content)


@pytest.mark.req("REQ-042")
async def test_req042_a_bad_call_does_not_use_up_the_turn() -> None:
    graph = graph_for(
        propose({"steps": [ADD]}, "bad"),
        propose({"new_title": "Team hours", "steps": [ADD]}, "good"),
        AIMessage("Done."),
    )

    result = await graph.ainvoke(ask(), config())

    assert result["__interrupt__"][0].value["proposal"]["dashboard_title"] == "Team hours"


@pytest.mark.req("REQ-042")
async def test_req042_a_second_proposal_of_one_turn_is_refused() -> None:
    cfg = config()
    graph = graph_for(
        propose({"new_title": "First", "steps": [ADD]}, "one"),
        propose({"new_title": "Second", "steps": [ADD]}, "two"),
        AIMessage("Done."),
    )
    first = await graph.ainvoke(ask(), cfg)
    pending = first["__interrupt__"][0]

    result = await graph.ainvoke(Command(resume={pending.id: {"approved": True}}), cfg)

    assert "__interrupt__" not in result
    refused = tool_results(result)[-1]
    assert refused.status == "error"
    assert ONE_PER_TURN in str(refused.content)


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize(("approved", "status"), [(True, "approved"), (False, "rejected")])
async def test_req043_resume_returns_the_decision_also_when_apply_removed_the_widget(
    approved: bool, status: str
) -> None:
    fakes, cfg = Fakes(), config()
    steps = [{"op": "remove", "widget_id": str(W1)}]
    graph = graph_for(
        propose({"dashboard_id": BOARD_ID, "steps": steps}), AIMessage("Done."), fakes=fakes
    )
    first = await graph.ainvoke(ask(), cfg)
    pending = first["__interrupt__"][0]
    # The API decided: the proposal has a decision, and an approved Apply removed the widget.
    fakes.decided = True
    if approved:
        fakes.widgets = [WIDGETS[1]]

    result = await graph.ainvoke(Command(resume={pending.id: {"approved": approved}}), cfg)

    (message,) = tool_results(result)
    assert message.status == "success"
    assert f'"status": "{status}"' in str(message.content)
    assert pending.value["proposal"]["id"] in str(message.content)
    assert result["messages"][-1].content == "Done."


@pytest.mark.req("REQ-042")
async def test_req042_an_ai_query_is_tried_and_its_sql_travels_with_the_step() -> None:
    fakes = Fakes()
    graph = graph_for(
        propose({"new_title": "Deals", "steps": [ADD, AI_ADD]}), AIMessage("Done."), fakes=fakes
    )

    result = await graph.ainvoke(ask(), config())

    step = result["__interrupt__"][0].value["proposal"]["changes"]["steps"][1]
    assert fakes.sql_tried == [(SQL, "bar")]
    assert step["sql"] == SQL
    assert step["spec"]["query"]["ai_query"] is True
    assert "SELECT" not in json.dumps(step["spec"])  # the spec never holds the SQL


@pytest.mark.req("REQ-037")
async def test_req037_an_ai_query_that_the_checks_refuse_gives_no_proposal() -> None:
    fakes = Fakes()
    fakes.sql_refused[SQL] = "the database rejected the query: column stage does not exist"
    kpi = {"op": "add", "spec": {**AI_SPEC, "type": "kpi"}, "sql": "SELECT 1 AS deals"}
    graph = graph_for(
        propose({"new_title": "Deals", "steps": [AI_ADD, kpi]}), AIMessage("Sorry."), fakes=fakes
    )

    result = await graph.ainvoke(ask(), config())

    assert "__interrupt__" not in result
    (message,) = tool_results(result)
    assert message.status == "error"
    assert "steps.0.sql: the database rejected the query" in str(message.content)
    # Every query is tried, so one answer names all problems.
    assert fakes.sql_tried == [(SQL, "bar"), ("SELECT 1 AS deals", "kpi")]


@pytest.mark.req("REQ-037")
async def test_req037_the_guard_refuses_a_proposal_whose_sql_names_sensitive_data() -> None:
    fakes = Fakes()
    step = {**AI_ADD, "sql": "SELECT name, salary FROM v_people"}
    graph = graph_for(
        propose({"new_title": "Pay", "steps": [ADD, step]}), AIMessage("Sorry."), fakes=fakes
    )

    result = await graph.ainvoke(ask(), config())

    assert "__interrupt__" not in result
    (message,) = tool_results(result)
    assert (message.status, message.content) == ("error", NOT_ALLOWED)
    assert fakes.sql_tried == []  # as for run_curated_sql: the tool does not run at all


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(("added", "pauses"), [(1, True), (2, False)])
async def test_req042_a_dashboard_holds_a_limited_number_of_ai_queries(
    added: int, pauses: bool
) -> None:
    fakes = Fakes()
    fakes.widgets = [
        Current(UUID(int=n + 1), {**AI_SPEC, "layout": {"w": 4, "h": 3}}, 0, 3 * n, "SELECT 1 AS n")
        for n in range(MAX_AI_QUERIES - 1)
    ]
    steps = [AI_ADD] * added
    graph = graph_for(
        propose({"dashboard_id": BOARD_ID, "steps": steps}), AIMessage("Sorry."), fakes=fakes
    )

    result = await graph.ainvoke(ask(), config())

    assert ("__interrupt__" in result) is pauses
    if not pauses:
        assert TOO_MANY_AI_QUERIES in str(tool_results(result)[0].content)
        assert fakes.sql_tried == []  # refused before any query runs


@pytest.mark.req("REQ-043")
async def test_req043_the_resume_after_a_decision_does_not_run_the_sql_again() -> None:
    fakes, cfg = Fakes(), config()
    graph = graph_for(
        propose({"new_title": "Deals", "steps": [AI_ADD]}), AIMessage("Done."), fakes=fakes
    )
    pending = (await graph.ainvoke(ask(), cfg))["__interrupt__"][0]
    fakes.decided = True

    result = await graph.ainvoke(Command(resume={pending.id: {"approved": True}}), cfg)

    assert result["messages"][-1].content == "Done."
    assert fakes.sql_tried == [(SQL, "bar")]


def closing_graph(m: Any, decision: str | None = None) -> Any:
    """A graph as the composition root builds it: a closed proposal keeps its call."""
    f = Fakes()
    tool = tool_of(f)
    seen: list[UUID] = []

    async def lookup(pid: UUID) -> str | None:
        seen.append(pid)
        return decision

    graph = build_graph(m, [tool], InMemorySaver(), close_call=make_close_call(lookup))
    graph.asked = seen  # type: ignore[attr-defined]
    return graph


def stopped_turn(last: AIMessage) -> dict[str, Any]:
    """The state that a turn leaves when it stops before the calls of `last` have a result."""
    return {"messages": [HumanMessage("build it"), last], "tool_calls": 1}


def turn_two(m: Any) -> list[Any]:
    """What the model got for the second question, without the system messages."""
    return [x for x in m.seen[-1] if not isinstance(x, SystemMessage)]


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    ("decision", "note"),
    [(None, ENDED), ("approved", APPLIED), ("rejected", DISCARDED)],
    ids=["not decided", "applied before the resume", "discarded before the resume"],
)
async def test_req042_a_new_message_closes_the_proposal_and_the_model_keeps_its_draft(
    decision: str | None, note: str
) -> None:
    args = {"new_title": "Team hours", "steps": [ADD]}
    m = model(propose(args), AIMessage("Changed."))
    graph = closing_graph(m, decision)
    first = await graph.ainvoke(ask(), config())
    call_id = first["messages"][-1].tool_calls[0]["id"]

    result = await graph.ainvoke(ask("Make it a table"), config(run="second"))

    assert "__interrupt__" not in result
    question, call, closed, again = turn_two(m)
    assert (question.content, again.content) == ("build it", "Make it a table")
    assert isinstance(again, HumanMessage)
    assert call.tool_calls[0]["args"] == args
    assert (closed.content, closed.tool_call_id, closed.name) == (note, call_id, "propose_changes")
    assert graph.asked == [proposal_id(call_id, ChangeSet.model_validate(args))]
    # The thread holds the question once, after the result.
    kept = (await graph.aget_state(config())).values["messages"]
    assert [type(x).__name__ for x in kept] == [
        "HumanMessage",
        "AIMessage",
        "ToolMessage",
        "HumanMessage",
        "AIMessage",
    ]


@pytest.mark.req("REQ-042")
async def test_req042_a_closed_proposal_also_answers_the_other_calls_of_its_message() -> None:
    m = model(AIMessage("Changed."))
    graph = closing_graph(m)
    both = AIMessage(
        "",
        tool_calls=[
            {"name": "get_metric", "args": {"name": "hours"}, "id": "m1"},
            {"name": "propose_changes", "args": {"new_title": "T", "steps": [ADD]}, "id": "p1"},
        ],
    )
    await graph.aupdate_state(config(), stopped_turn(both), "agent")

    await graph.ainvoke(ask("Make it a table"), config(run="second"))

    results = {x.tool_call_id: x.content for x in turn_two(m) if isinstance(x, ToolMessage)}
    assert results == {"m1": NOT_RUN, "p1": ENDED}


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    "stopped",
    [
        {"name": "propose_changes", "args": {"steps": [ADD]}, "id": "p1"},
        {"name": "get_metric", "args": {"name": "hours"}, "id": "m1"},
    ],
    ids=["a proposal that was never valid", "another tool"],
)
async def test_req042_a_stopped_call_that_is_no_proposal_leaves_the_thread(
    stopped: dict[str, Any],
) -> None:
    m = model(AIMessage("Hello."))
    graph = closing_graph(m)
    dangling = AIMessage("", tool_calls=[stopped])
    await graph.aupdate_state(config(), stopped_turn(dangling), "agent")

    await graph.ainvoke(ask("Another question"), config(run="second"))

    assert [x.content for x in turn_two(m)] == ["build it", "Another question"]


@pytest.mark.req("REQ-042")
async def test_req042_a_query_that_the_compiler_refuses_is_an_error_for_each_step() -> None:
    unknown = {**SPEC, "query": {"metric": "happiness"}}
    two_dimensions = {
        **SPEC,
        "type": "bar",
        "query": {"metric": "hours", "dimensions": ["team", "person"]},
    }
    ratio = {"metric": "billable_ratio", "dimensions": ["team"]}
    ring = {**SPEC, "type": "donut", "query": ratio}
    steps = [ADD, *({"op": "add", "spec": s} for s in (unknown, two_dimensions, ring))]
    graph = graph_for(propose({"new_title": "T", "steps": steps}), AIMessage("Sorry."))

    result = await graph.ainvoke(ask(), config())

    assert "__interrupt__" not in result
    (error,) = tool_results(result)
    assert error.status == "error"
    assert "steps.1.spec.query: unknown metric happiness" in str(error.content)
    assert "steps.2.spec.query: one dimension per query" in str(error.content)
    assert "steps.3.spec.query: metric billable_ratio has no parts" in str(error.content)
    assert "steps.0" not in str(error.content)


@pytest.mark.integration
@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-040")
async def test_req042_req040_proposal_stays_pending_after_restart_and_writes_no_app_row(
    migrated_url: str,  # noqa: F811
) -> None:
    conninfo = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")
    thread = thread_id("tenant-one", "user-a", "proposal")
    engine = create_engine(migrated_url)
    args = {"new_title": "Team hours", "steps": [ADD]}

    def app_rows() -> list[tuple[str, int]]:
        with engine.connect() as c:
            tables = c.execute(
                text("select table_name from information_schema.tables where table_schema = 'app'")
            ).scalars()
            counts = []
            for t in tables:
                query = f'select count(*) from app."{t}"'  # noqa: S608  # names come from the catalog
                counts.append((t, c.execute(text(query)).scalar_one()))
            return sorted(counts)

    def graph_on(saver: Any, *script: AIMessage) -> Any:
        return build_graph(model(*script), [tool_of(Fakes())], saver)

    before = app_rows()
    try:
        async with open_checkpointer(conninfo, "tenant-one", "user-a") as saver:
            await graph_on(saver, propose(args)).ainvoke(ask(), config(thread))
        # A new connection and a new graph stand for the restarted API.
        async with open_checkpointer(conninfo, "tenant-one", "user-a") as saver:
            graph = graph_on(saver, AIMessage("Done."))
            (pending,) = (await graph.aget_state(config(thread))).interrupts
            changes = ChangeSet.model_validate(args)
            assert pending.value["proposal"]["hash"] == changes_hash(changes, state_hash([]))
            result = await graph.ainvoke(Command(resume={"approved": True}), config(thread))
        assert '"status": "approved"' in str(tool_results(result)[0].content)
        assert app_rows() == before
    finally:
        # test_live_lookup scans every checkpoint row for data blocks, so leave none behind.
        with engine.begin() as conn:
            for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                conn.execute(text(f"DELETE FROM agent.{table} WHERE thread_id = :t"), {"t": thread})  # noqa: S608
        engine.dispose()
