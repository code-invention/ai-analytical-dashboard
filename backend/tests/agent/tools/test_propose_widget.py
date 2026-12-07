"""propose_widget pauses the graph with a pending proposal and writes nothing (REQ-042, REQ-040)."""

from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from sqlalchemy import create_engine, text

from agent.test_graph import model
from aiad.agent.checkpointer import open_checkpointer, thread_id
from aiad.agent.graph import build_graph
from aiad.agent.tools.propose_widget import ONE_PER_TURN, make_propose_widget, spec_hash
from aiad.dashboards.spec import WidgetSpec
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Revenue",
    "query": {"metric": "revenue", "time_range": "last_30d"},
}
CURRENT: dict[str, Any] = {**SPEC, "title": "Old revenue"}


async def load_current(widget_id: str) -> dict[str, Any] | None:
    return CURRENT if widget_id == "w1" else None


def propose(args: dict[str, Any]) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": "propose_widget", "args": args, "id": "x"}])


def graph_for(*script: AIMessage, saver: Any = None) -> Any:
    tool = make_propose_widget(user_id="user-a", dashboard_id="dash-1", load_current=load_current)
    return build_graph(model(*script), [tool], saver or InMemorySaver())


def config(thread: str = "t1") -> Any:
    return {"configurable": {"thread_id": thread, "run_id": thread}}


async def pending(graph: Any, cfg: Any) -> dict[str, Any]:
    snapshot = await graph.aget_state(cfg)
    assert snapshot.next == ("tools",)
    proposal: dict[str, Any] = snapshot.tasks[0].interrupts[0].value["proposal"]
    return proposal


@pytest.mark.req("REQ-042")
async def test_req042_new_widget_pauses_with_the_proposal() -> None:
    graph = graph_for(propose({"spec": SPEC}), AIMessage("Done."))
    result = await graph.ainvoke({"messages": [HumanMessage("add revenue")]}, config())
    proposal = result["__interrupt__"][0].value["proposal"]
    valid = WidgetSpec.model_validate(SPEC)
    assert proposal["spec"] == valid.model_dump(mode="json")
    assert proposal["spec_hash"] == spec_hash(valid)
    assert (proposal["user_id"], proposal["dashboard_id"]) == ("user-a", "dash-1")
    assert proposal["current_spec"] is None
    assert proposal["id"]


@pytest.mark.req("REQ-042")
async def test_req042_change_carries_the_current_spec() -> None:
    graph = graph_for(propose({"spec": SPEC, "target_widget_id": "w1"}), AIMessage("Done."))
    result = await graph.ainvoke({"messages": [HumanMessage("rename")]}, config())
    proposal = result["__interrupt__"][0].value["proposal"]
    assert proposal["current_spec"] == CURRENT
    assert proposal["target_widget_id"] == "w1"


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    "args",
    [
        {"spec": {**SPEC, "query": {"sql": "select 1"}}},
        {"spec": {**SPEC, "type": "pie"}},
        {"spec": SPEC, "target_widget_id": "other-users-widget"},
    ],
)
async def test_req042_invalid_spec_or_unknown_widget_returns_an_error_and_no_pause(
    args: dict[str, Any],
) -> None:
    graph = graph_for(propose(args), AIMessage("Sorry."))
    result = await graph.ainvoke({"messages": [HumanMessage("add")]}, config())
    assert "__interrupt__" not in result
    errors = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert errors[0].status == "error"


@pytest.mark.req("REQ-042")
async def test_req042_resume_returns_the_decision_with_the_same_proposal_id() -> None:
    graph = graph_for(propose({"spec": SPEC}), AIMessage("Done."))
    first = await graph.ainvoke({"messages": [HumanMessage("add")]}, config())
    proposal_id = first["__interrupt__"][0].value["proposal"]["id"]
    result = await graph.ainvoke(Command(resume={"approved": False}), config())
    tool_message = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    assert f'"proposal_id": "{proposal_id}"' in str(tool_message.content)
    assert '"status": "rejected"' in str(tool_message.content)
    assert result["messages"][-1].content == "Done."


@pytest.mark.integration
@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-040")
async def test_req042_req040_proposal_stays_pending_after_restart_and_writes_no_app_row(
    migrated_url: str,  # noqa: F811
) -> None:
    conninfo = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")
    thread = thread_id("tenant-one", "user-a", "proposal")
    engine = create_engine(migrated_url)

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

    before = app_rows()
    async with open_checkpointer(conninfo, "tenant-one", "user-a") as saver:
        graph = graph_for(propose({"spec": SPEC}), saver=saver)
        await graph.ainvoke({"messages": [HumanMessage("add")]}, config(thread))
    # A new connection and a new graph stand for the restarted API.
    async with open_checkpointer(conninfo, "tenant-one", "user-a") as saver:
        graph = graph_for(AIMessage("Done."), saver=saver)
        proposal = await pending(graph, config(thread))
        assert proposal["spec_hash"] == spec_hash(WidgetSpec.model_validate(SPEC))
        result = await graph.ainvoke(Command(resume={"approved": True}), config(thread))
    assert '"status": "approved"' in str(
        next(m for m in result["messages"] if isinstance(m, ToolMessage)).content
    )
    assert app_rows() == before
    engine.dispose()


@pytest.mark.req("REQ-042")
async def test_req042_a_second_proposal_of_one_message_is_refused_without_an_interrupt() -> None:
    calls = [{"name": "propose_widget", "args": {"spec": SPEC}, "id": i} for i in ("a", "b")]
    graph = graph_for(AIMessage("Done."))
    # The fake model gives every call of a message the same ID, so seed the two calls.
    seed = {"messages": [HumanMessage("two"), AIMessage("", tool_calls=calls)], "tool_calls": 2}
    await graph.aupdate_state(config(), seed, "agent")
    result = await graph.ainvoke(None, config())
    assert len(result["__interrupt__"]) == 1
    assert (await pending(graph, config()))["id"] == result["__interrupt__"][0].value["proposal"][
        "id"
    ]
    done = await graph.ainvoke(Command(resume={"approved": True}), config())
    results = {
        m.tool_call_id: str(m.content) for m in done["messages"] if isinstance(m, ToolMessage)
    }
    assert "approved" in results["a"] and ONE_PER_TURN in results["b"]


@pytest.mark.req("REQ-042")
async def test_req042_a_new_user_message_allows_a_new_proposal() -> None:
    first = AIMessage(
        "", tool_calls=[{"name": "propose_widget", "args": {"spec": SPEC}, "id": "a"}]
    )
    second = AIMessage(
        "", tool_calls=[{"name": "propose_widget", "args": {"spec": SPEC}, "id": "b"}]
    )
    graph = graph_for(first, AIMessage("Done."), second)
    await graph.ainvoke({"messages": [HumanMessage("one")]}, config())
    await graph.ainvoke(Command(resume={"approved": True}), config())
    cfg = {"configurable": {"thread_id": "t1", "run_id": "r2"}}
    result = await graph.ainvoke({"messages": [HumanMessage("two")]}, cfg)
    assert result["__interrupt__"][0].value["proposal"]["id"]


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    "bad_args",
    [{"spec": {"type": "pie"}}, {"spec": SPEC, "target_widget_id": "other-users-widget"}],
    ids=["invalid_spec", "unknown_target"],
)
async def test_req042_a_rejected_call_does_not_use_up_the_turn(bad_args: dict[str, Any]) -> None:
    graph = graph_for(propose(bad_args), propose({"spec": SPEC}))
    result = await graph.ainvoke({"messages": [HumanMessage("add")]}, config())
    assert result["__interrupt__"][0].value["proposal"]["id"]


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize("approved", [True, False])
async def test_req042_a_second_proposal_in_a_later_step_is_refused_as_an_error(
    approved: bool,
) -> None:
    graph = graph_for(propose({"spec": SPEC}), propose({"spec": SPEC}), AIMessage("Done."))
    await graph.ainvoke({"messages": [HumanMessage("add")]}, config())
    done = await graph.ainvoke(Command(resume={"approved": approved}), config())
    assert "__interrupt__" not in done
    first, second = [m for m in done["messages"] if isinstance(m, ToolMessage)]
    assert first.status != "error" and second.status == "error"
    assert ONE_PER_TURN in str(second.content)


@pytest.mark.req("REQ-042")
async def test_req042_invalid_call_one_then_valid_call_two_both_error_and_next_works() -> None:
    calls = [
        {"name": "propose_widget", "args": {"spec": {"type": "pie"}}, "id": "a"},
        {"name": "propose_widget", "args": {"spec": SPEC}, "id": "b"},
    ]
    third = AIMessage(
        "", tool_calls=[{"name": "propose_widget", "args": {"spec": SPEC}, "id": "x"}]
    )
    graph = graph_for(third)
    seed = {"messages": [HumanMessage("two"), AIMessage("", tool_calls=calls)], "tool_calls": 2}
    await graph.aupdate_state(config(), seed, "agent")
    result = await graph.ainvoke(None, config())
    errors = [m.tool_call_id for m in result["messages"] if getattr(m, "status", "") == "error"]
    assert errors == ["a", "b"]  # both errors, so neither counts and the next call may pause
    assert result["__interrupt__"][0].value["proposal"]["id"]
