"""Audit rows for tool calls that the agent guard refuses (REQ-055). No database needed."""

from decimal import Decimal
from typing import Any, cast

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from agent.test_graph import FakeModel, model
from aiad.agent.graph import NOT_ALLOWED, ask, build_graph
from aiad.agent.prompts import LANGUAGE_NOTE, LIMIT_NOTE
from aiad.audit.callback import AuditCallback
from aiad.audit.writer import AuditEvent, AuditWriter

pytestmark = pytest.mark.req("REQ-055")

SALARY_SQL = "SELECT name, salary FROM curated.people"


class FakeWriter:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def write(self, event: AuditEvent) -> None:
        self.events.append(event)

    def refused(self) -> list[AuditEvent]:
        return [e for e in self.events if e.input_summary.startswith("refused:")]


def _callback(writer: FakeWriter) -> AuditCallback:
    return AuditCallback(
        cast(AuditWriter, writer), lambda *_: Decimal(0), "tenant-a", "user-a", request_id="req-1"
    )


def _tools(ran: list[str]) -> list[Any]:
    @tool
    def run_curated_sql(sql: str) -> str:
        """Run SQL."""
        ran.append(sql)
        return "1 row"

    @tool
    def plain(query: str) -> str:
        """Return plain text."""
        ran.append(query)
        return "text"

    return [run_curated_sql, plain]


def _calls(*calls: tuple[str, dict[str, Any]]) -> AIMessage:
    return AIMessage(
        "", tool_calls=[{"name": n, "args": a, "id": f"id{i}"} for i, (n, a) in enumerate(calls)]
    )


async def _turn(writer: FakeWriter, ran: list[str], first: AIMessage) -> FakeModel:
    m = model(first, AIMessage("done"))
    graph = build_graph(m, _tools(ran), InMemorySaver())
    await ask(graph, "What is open?", "t1", callbacks=[_callback(writer)])
    return m


async def test_req055_unknown_tool_writes_one_refused_row() -> None:
    writer, ran = FakeWriter(), list[str]()
    m = await _turn(writer, ran, _calls(("delete_everything", {"x": "1"})))
    assert ran == []
    assert NOT_ALLOWED in str(m.seen[1][-2].content)
    (row,) = writer.refused()
    assert (row.step_type, row.status) == ("tool_call", "failed")
    assert row.tool_name == "delete_everything"
    assert row.input_summary == "refused:not_in_allowlist"
    assert (row.tenant_id, row.user_id, row.request_id) == ("tenant-a", "user-a", "req-1")


async def test_req055_sensitive_sql_writes_one_refused_row_without_the_sql() -> None:
    writer, ran = FakeWriter(), list[str]()
    await _turn(writer, ran, _calls(("run_curated_sql", {"sql": SALARY_SQL})))
    assert ran == []
    (row,) = writer.refused()
    assert (row.step_type, row.status, row.tool_name) == ("sql", "failed", "run_curated_sql")
    assert row.input_summary == "refused:sensitive_sql"
    assert not any("salary" in e.input_summary.lower() for e in writer.events)


async def test_req055_allowed_and_refused_calls_in_one_turn_both_get_a_row() -> None:
    writer, ran = FakeWriter(), list[str]()
    await _turn(writer, ran, _calls(("plain", {"query": "q"}), ("nope", {})))
    assert ran == ["q"]
    (row,) = writer.refused()
    assert row.tool_name == "nope"
    allowed = [e for e in writer.events if e.step_type == "tool_call" and e.tool_name == "plain"]
    assert len(allowed) == 1
    assert allowed[0].status == "ok"


@pytest.mark.parametrize("name", ["bad name", "x" * 65, "drop;table", "naïve"])
async def test_req055_untrusted_tool_name_is_stored_as_unknown(name: str) -> None:
    writer, ran = FakeWriter(), list[str]()
    await _turn(writer, ran, _calls((name, {})))
    (row,) = writer.refused()
    assert row.tool_name == "unknown"


async def test_req055_model_call_summary_is_the_question_not_the_language_note() -> None:
    writer, ran = FakeWriter(), list[str]()
    m = await _turn(writer, ran, _calls(("plain", {"query": "x"})))
    assert str(m.seen[0][-1].content) == LANGUAGE_NOTE  # the note is the last model input
    summaries = [e.input_summary for e in writer.events if e.step_type == "model_call"]
    assert len(summaries) == 2
    assert summaries[0] == "What is open?"
    assert LANGUAGE_NOTE not in summaries
    assert all(not s.startswith("Reply in the language") for s in summaries)


def _limit_tools() -> list[Any]:
    @tool
    def plain(query: str) -> str:
        """Return plain text."""
        return "audited result"

    @tool
    def search_knowledge(query: str) -> str:
        """Return a knowledge passage."""
        return "PASSAGE-TEXT"

    return [plain, search_knowledge]


async def _limit_turn(tool_name: str) -> tuple[FakeModel, list[str]]:
    writer = FakeWriter()
    step = _calls((tool_name, {"query": "x"}))
    m = model(step, step, step, AIMessage("done"))
    graph = build_graph(m, _limit_tools(), InMemorySaver(), max_tool_calls=2)
    await ask(graph, "What is open?", "t1", callbacks=[_callback(writer)])
    return m, [e.input_summary for e in writer.events if e.step_type == "model_call"]


async def test_req055_limit_call_summary_is_the_last_non_system_message() -> None:
    m, summaries = await _limit_turn("plain")
    assert len(summaries) == 4  # three agent calls and the limit call
    request = m.seen[-1]
    assert [x.content for x in request[-2:]] == [LIMIT_NOTE, LANGUAGE_NOTE]
    last = [x for x in request if x.type != "system"][-1]
    assert summaries[-1] == str(last.content)
    assert summaries[-1] not in (LIMIT_NOTE, LANGUAGE_NOTE)


async def test_req055_limit_call_summary_never_holds_an_unaudited_result() -> None:
    m, summaries = await _limit_turn("search_knowledge")
    assert any("PASSAGE-TEXT" in str(x.content) for x in m.seen[-1])  # the model sees it
    assert not any("PASSAGE-TEXT" in s for s in summaries)
    assert summaries[-1] not in (LIMIT_NOTE, LANGUAGE_NOTE)
