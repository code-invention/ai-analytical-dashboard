"""Chat event stream without a database (REQ-035, REQ-036, REQ-072)."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool, tool
from langgraph.checkpoint.memory import InMemorySaver

from agent.test_graph import call, model
from aiad.agent.data_blocks import block_bodies, data_block
from aiad.agent.graph import build_graph
from aiad.agent.prompts import STOP_MESSAGE
from aiad.agent.stream import Event, frame, run_events, sse_frames, turn_sources
from aiad.agent.tools.live_lookup import LOOKUP_TOOLS, REMOVED


@tool
def get_metric(name: str) -> str:
    """Return an approved metric."""
    return json.dumps(
        {
            "metric": {"key": name, "version": 3, "draft": False},
            "freshness": [{"source": "moco", "lastSyncAt": "2026-12-01T06:00:00Z"}],
            "value": 42,
        }
    )


def real_get_metric(draft: bool) -> BaseTool:
    """A tool with the output shape of the real `get_metric`: a dict with a string `metric`."""

    async def run(name: str) -> dict[str, Any]:
        return {
            "metric": name,
            "columns": ["total"],
            "rows": [[42]],
            "definitionVersion": 2,
            "definitionStatus": "draft" if draft else "approved",
            "draftDefinition": draft,
            "freshness": [{"source": "moco", "lastSuccessAt": "2026-12-01T06:00:00Z"}],
            "filterNotes": [],
        }

    return StructuredTool.from_function(coroutine=run, name="get_metric", description="Metric.")


@tool
def run_curated_sql(query: str) -> str:
    """Run a curated query."""
    return json.dumps({"rows": [[1]]})


@tool
def make_widget() -> str:
    """Build a widget."""
    return json.dumps({"widget": {"type": "kpi"}})


@tool
def boom() -> str:
    """Fail."""
    raise RuntimeError("synthetic secret detail")


def tool_call(name: str, args: dict[str, str], call_id: str) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


async def collect(events: AsyncIterator[Event]) -> list[Event]:
    return [e async for e in events]


def names(events: list[Event]) -> list[str]:
    return [e["event"] for e in events]


@pytest.mark.req("REQ-035")
async def test_req035_first_token_comes_before_done() -> None:
    graph = build_graph(model(AIMessage("Hello.")), [], InMemorySaver())
    events = await collect(run_events(graph, "Hi", "t1"))
    assert names(events) == ["token", "done"]
    assert events[0]["text"] == "Hello."


@pytest.mark.req("REQ-036")
async def test_req036_sources_come_before_done_with_metric_freshness_and_queries() -> None:
    m = model(
        call("hours"),
        tool_call("run_curated_sql", {"query": "select 1"}, "y"),
        AIMessage("Hours are 42."),
    )
    graph = build_graph(m, [get_metric, run_curated_sql], InMemorySaver())
    events = await collect(run_events(graph, "Hours?", "t1"))

    assert names(events) == ["status", "status", "token", "sources", "done"]
    assert [e["text"] for e in events[:2]] == ["get_metric", "run_curated_sql"]
    sources = events[3]["sources"]
    assert sources["metrics"] == [{"key": "hours", "version": 3, "draft": False}]
    assert sources["freshness"][0]["source"] == "moco"
    assert sources["toolCalls"] == ["get_metric", "run_curated_sql"]
    assert "select 1" in sources["queries"][0]


@pytest.mark.req("REQ-036")
@pytest.mark.parametrize("draft", [True, False])
async def test_req036_real_get_metric_shape_fills_sources_metrics(draft: bool) -> None:
    m = model(call("hours"), AIMessage("Hours are 42."))
    graph = build_graph(m, [real_get_metric(draft)], InMemorySaver())
    events = await collect(run_events(graph, "Hours?", "t1"))
    sources = next(e for e in events if e["event"] == "sources")["sources"]
    assert sources["metrics"] == [{"key": "hours", "version": 2, "draft": draft}]
    assert sources["freshness"][0]["lastSuccessAt"] == "2026-12-01T06:00:00Z"


@pytest.mark.req("REQ-036")
async def test_req036_a_result_without_metric_leaves_sources_metrics_empty() -> None:
    m = model(tool_call("run_curated_sql", {"query": "select 1"}, "y"), AIMessage("Done."))
    graph = build_graph(m, [run_curated_sql], InMemorySaver())
    events = await collect(run_events(graph, "Q", "t1"))
    sources = next(e for e in events if e["event"] == "sources")["sources"]
    assert sources["metrics"] == []


@pytest.mark.req("REQ-036")
async def test_req036_widget_result_becomes_a_widget_event() -> None:
    m = model(tool_call("make_widget", {}, "w"), AIMessage("Done."))
    graph = build_graph(m, [make_widget], InMemorySaver())
    events = await collect(run_events(graph, "Show", "t1"))
    assert events[1] == {"event": "widget", "widget": {"type": "kpi"}}


@pytest.mark.req("REQ-072")
async def test_req072_deadline_sends_an_error_event_then_done() -> None:
    m = model(call(), delay=0.05)
    graph = build_graph(m, [get_metric], InMemorySaver(), max_tool_calls=1000)
    events = await collect(run_events(graph, "q", "t1", timeout_seconds=0.2))
    assert events[-2:] == [{"event": "error", "text": STOP_MESSAGE}, {"event": "done"}]


@pytest.mark.req("REQ-035")
async def test_req035_a_failing_tool_sends_an_error_event_without_its_text() -> None:
    m = model(tool_call("boom", {}, "b"))
    graph = build_graph(m, [boom], InMemorySaver())
    events = await collect(run_events(graph, "q", "t1"))
    assert names(events)[-2:] == ["error", "done"]
    assert "synthetic" not in events[-2]["text"]


@pytest.mark.req("REQ-035")
async def test_req035_heartbeat_comment_while_the_agent_is_silent() -> None:
    async def slow() -> AsyncIterator[Event]:
        await asyncio.sleep(0.25)
        yield {"event": "done"}

    frames = [f async for f in sse_frames(slow(), heartbeat_seconds=0.1)]
    assert frames[0] == ": heartbeat\n\n"
    assert frames[-1] == frame({"event": "done"})
    assert frames[-1].startswith("event: done\ndata: ")


def _equal_script(case: str) -> tuple[list[AIMessage], list[BaseTool]]:
    sql = tool_call("run_curated_sql", {"sql": "select 1"}, "y")
    sensitive = tool_call("run_curated_sql", {"sql": "select salary from t"}, "z")
    unknown = tool_call("drop_everything", {}, "u")
    done = AIMessage("Hours are 42.")
    scripts = {
        "tools": [call("hours"), sql, done],
        "real_metric": [call("hours"), done],
        "refused_sensitive_sql": [call("hours"), sensitive, done],
        "refused_not_allowed": [call("hours"), unknown, done],
        "only_refused": [sensitive, done],
    }
    tools = [real_get_metric(False)] if case == "real_metric" else [get_metric]
    return scripts[case], [*tools, run_curated_sql]


@pytest.mark.req("REQ-036")
@pytest.mark.parametrize(
    "case",
    ["tools", "real_metric", "refused_sensitive_sql", "refused_not_allowed", "only_refused"],
)
async def test_req036_saved_turn_sources_equal_the_streamed_sources_event(case: str) -> None:
    script, tools = _equal_script(case)
    graph = build_graph(model(*script), tools, InMemorySaver())
    events = await collect(run_events(graph, "Hours?", "t1"))
    state = await graph.aget_state({"configurable": {"thread_id": "t1"}})

    streamed = next((e["sources"] for e in events if e["event"] == "sources"), None)
    saved = turn_sources(state.values["messages"])
    assert saved == streamed
    assert "salary" not in json.dumps(saved) and "drop_everything" not in json.dumps(saved)


@pytest.mark.req("REQ-036")
def test_req036_hidden_lookup_result_keeps_the_call_but_has_no_freshness() -> None:
    name = next(iter(LOOKUP_TOOLS))
    messages = [
        AIMessage("", tool_calls=[{"name": name, "args": {}, "id": "l"}]),
        ToolMessage(REMOVED, tool_call_id="l", name=name),
        AIMessage("Done."),
    ]
    sources = turn_sources(messages)
    assert sources is not None
    assert sources["toolCalls"] == [name]
    assert sources["freshness"] == []


@pytest.mark.req("REQ-036")
def test_req036_block_of_another_source_is_not_the_tools_own_result() -> None:
    other = data_block("client", "c1", {"metric": {"key": "x", "version": 1, "draft": False}})
    messages = [
        AIMessage("", tool_calls=[{"name": "resolve_entity", "args": {}, "id": "r"}]),
        ToolMessage(other, tool_call_id="r", name="resolve_entity"),
    ]
    sources = turn_sources(messages)
    assert sources is not None
    assert sources["metrics"] == []


@pytest.mark.req("REQ-036")
def test_req036_block_bodies_skip_invalid_json_and_non_objects() -> None:
    invalid = '<data source="t" id="1">\n{not json\n</data>'
    array = '<data source="t" id="1">\n[1, 2]\n</data>'
    assert block_bodies(invalid) == []
    assert block_bodies(array) == []
    assert block_bodies(data_block("t", "1", {"a": 1})) == [{"a": 1}]


@pytest.mark.req("REQ-036")
def test_req036_saved_turn_without_a_tool_has_no_sources() -> None:
    assert turn_sources([AIMessage("Hello.")]) is None
