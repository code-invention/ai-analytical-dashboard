"""show_chart puts a checked chart under the answer and saves nothing (REQ-035, REQ-037)."""

import json
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent.test_graph import model
from aiad.agent.data_blocks import data_block
from aiad.agent.graph import NOT_ALLOWED, NOT_RUN, build_graph
from aiad.agent.stream import run_events
from aiad.agent.tools.show_chart import TOOL_NAME, chart_of, charts, make_show_chart, payload

SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "line",
    "title": "Hours per month",
    "query": {"metric": "hours", "time_range": "2026-01/2026-06"},
}
AI_SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "bar",
    "title": "Deals by stage",
    "query": {"ai_query": True},
}
SQL = "SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage"


class Fakes:
    def __init__(self) -> None:
        self.sql_tried: list[tuple[str, str]] = []
        self.sql_refused: dict[str, str] = {}

    async def sql_problem(self, sql: str, kind: str) -> str | None:
        self.sql_tried.append((sql, kind))
        return self.sql_refused.get(sql)


def show(args: dict[str, Any]) -> AIMessage:
    # The fake model gives the call of its first reply the ID "c0".
    return AIMessage("", tool_calls=[{"name": TOOL_NAME, "args": args, "id": "x"}])


async def run(*script: AIMessage, fakes: Fakes | None = None) -> list[Any]:
    """The messages of the thread after one turn with the tool."""
    tool = make_show_chart(sql_problem=(fakes or Fakes()).sql_problem)
    graph = build_graph(model(*script), [tool], InMemorySaver())
    config: Any = {"configurable": {"thread_id": "t1", "run_id": "first"}}
    result = await graph.ainvoke({"messages": [HumanMessage("show it")]}, config)
    messages: list[Any] = result["messages"]
    return messages


def results(messages: list[Any]) -> list[ToolMessage]:
    return [m for m in messages if isinstance(m, ToolMessage)]


@pytest.mark.req("REQ-035")
async def test_req035_a_chart_on_a_metric_is_in_the_thread_with_the_id_of_its_call() -> None:
    messages = await run(show({"spec": SPEC}), AIMessage("Here it is."))

    (result,) = results(messages)
    assert result.status == "success"
    shown = charts(messages)
    assert list(shown) == ["c0"]
    chart = payload("c0", shown["c0"])
    assert (chart["id"], chart["sql"]) == ("c0", None)
    assert chart["spec"]["query"]["metric"] == "hours"
    assert chart["spec"]["title"] == "Hours per month"


@pytest.mark.req("REQ-037")
async def test_req037_a_chart_on_an_ai_query_keeps_its_sql_and_the_tool_tries_it_once() -> None:
    fakes = Fakes()
    messages = await run(show({"spec": AI_SPEC, "sql": SQL}), AIMessage("Done."), fakes=fakes)

    assert fakes.sql_tried == [(SQL, "bar")]
    chart = charts(messages)["c0"]
    assert chart.sql == SQL
    assert chart.spec.query.ai_query is True


@pytest.mark.req("REQ-035")
@pytest.mark.parametrize(
    ("args", "problem"),
    [
        ({"spec": {**SPEC, "type": "pie"}}, "Invalid chart: spec.type"),
        ({"spec": {**SPEC, "query": {"metric": "happiness"}}}, "unknown metric happiness"),
        ({"spec": {**SPEC, "type": "donut"}}, "spec.query: a donut needs one dimension"),
        ({"spec": SPEC, "sql": SQL}, "set sql exactly when"),
        ({"spec": AI_SPEC}, "set sql exactly when"),
    ],
)
async def test_req035_a_chart_that_is_not_valid_gives_the_model_the_problem_and_no_chart(
    args: dict[str, Any], problem: str
) -> None:
    messages = await run(show(args), AIMessage("Sorry."))

    (result,) = results(messages)
    assert result.status == "error"
    assert problem in str(result.content)
    assert charts(messages) == {}


@pytest.mark.req("REQ-037")
async def test_req037_sql_that_the_checks_refuse_gives_no_chart() -> None:
    fakes = Fakes()
    fakes.sql_refused[SQL] = "the query has no number column"
    messages = await run(show({"spec": AI_SPEC, "sql": SQL}), AIMessage("Sorry."), fakes=fakes)

    (result,) = results(messages)
    assert result.status == "error"
    assert "Invalid chart: sql: the query has no number column" in str(result.content)
    assert charts(messages) == {}


@pytest.mark.req("REQ-070")
async def test_req070_the_guard_refuses_a_chart_whose_sql_names_sensitive_data() -> None:
    fakes = Fakes()
    sql = "SELECT name, salary FROM core.person"
    messages = await run(show({"spec": AI_SPEC, "sql": sql}), AIMessage("No."), fakes=fakes)

    (result,) = results(messages)
    assert result.content == NOT_ALLOWED
    assert fakes.sql_tried == []  # the tool did not run
    assert charts(messages) == {}


@pytest.mark.req("REQ-035")
def test_req035_only_a_real_result_of_the_tool_is_a_chart() -> None:
    def block(chart_id: str, source: str = TOOL_NAME) -> str:
        widget = {"id": chart_id, "spec": SPEC, "sql": None}
        return data_block(source, chart_id, {"shown": True, "widget": widget})

    def result(call_id: str, content: str, name: str = TOOL_NAME, **kw: Any) -> ToolMessage:
        return ToolMessage(content, tool_call_id=call_id, name=name, **kw)

    messages = [
        result("a", block("a")),
        # A call that a stopped turn left without a result.
        result("b", NOT_RUN),
        # A result that names another call.
        result("c", block("a")),
        # Another tool cannot make a chart, and neither can a failed call.
        result("d", block("d", "get_metric"), "get_metric"),
        result("e", block("e"), status="error"),
        # Plain JSON is not the form in which the graph saves a result.
        result("f", json.dumps({"widget": {"id": "f", "spec": SPEC, "sql": None}})),
    ]

    assert list(charts(messages)) == ["a"]
    assert chart_of("not a mapping") is None
    assert chart_of({"spec": {"type": "kpi"}}) is None


@pytest.mark.req("REQ-035")
async def test_req035_the_stream_sends_the_chart_as_a_widget_event() -> None:
    tool = make_show_chart(sql_problem=Fakes().sql_problem)
    m = model(show({"spec": AI_SPEC, "sql": SQL}), AIMessage("Here it is."))
    graph = build_graph(m, [tool], InMemorySaver())

    events = [e async for e in run_events(graph, "show it", "t1")]

    (widget,) = [e["widget"] for e in events if e["event"] == "widget"]
    assert (widget["id"], widget["sql"]) == ("c0", SQL)
    assert widget["spec"]["title"] == "Deals by stage"
    assert [e["event"] for e in events][-2:] == ["sources", "done"]
