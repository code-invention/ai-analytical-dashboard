"""Input summaries of audit rows are readable text under the audit content rules (REQ-055,
REQ-056). No database needed."""

import json
from decimal import Decimal
from typing import Any, cast
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import LLMResult
from langgraph.types import Command

from aiad.audit.callback import UNAUDITED_RESULTS, AuditCallback
from aiad.audit.writer import MAX_SUMMARY, AuditEvent, AuditWriter

pytestmark = pytest.mark.req("REQ-055")

QUESTION = "How many hours did the team book last week?"
RESULT_TEXT = "RESULT-TEXT-OF-TOOL"
AUDITED = ["get_metric", "run_curated_sql"]
UNAUDITED = sorted(UNAUDITED_RESULTS)


class Collect:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def write(self, event: AuditEvent) -> None:
        self.events.append(event)


def _callback(writer: Collect) -> AuditCallback:
    return AuditCallback(cast(AuditWriter, writer), lambda *_: Decimal(0), "t", "u")


async def _question_row(inputs: Any) -> str:
    writer = Collect()
    run = uuid4()
    cb = _callback(writer)
    await cb.on_chain_start({}, inputs, run_id=run)
    await cb.on_chain_end({}, run_id=run)
    (event,) = writer.events
    assert event.step_type == "question"
    return event.input_summary


async def _model_row(history: list[BaseMessage]) -> str:
    writer = Collect()
    run = uuid4()
    cb = _callback(writer)
    await cb.on_chat_model_start({}, [history], run_id=run)
    await cb.on_llm_end(LLMResult(generations=[]), run_id=run)
    (event,) = writer.events
    return event.input_summary


def _after_tool(tool: str) -> list[BaseMessage]:
    call = {"name": tool, "args": {}, "id": "c1"}
    return [
        HumanMessage(QUESTION),
        AIMessage("", tool_calls=[call]),
        ToolMessage(RESULT_TEXT, tool_call_id="c1", name=tool),
    ]


async def test_req055_question_row_is_the_question_text() -> None:
    assert await _question_row({"messages": [HumanMessage(QUESTION)]}) == QUESTION


async def test_req055_question_row_has_no_message_repr() -> None:
    summary = await _question_row({"messages": [HumanMessage(QUESTION)]})
    assert "additional_kwargs" not in summary
    assert "content=" not in summary


async def test_req055_question_row_is_cut_at_the_summary_limit() -> None:
    summary = await _question_row({"messages": [HumanMessage("q" * (MAX_SUMMARY + 50))]})
    assert summary == "q" * MAX_SUMMARY


async def test_req055_question_row_of_a_plain_input_is_kept() -> None:
    assert await _question_row({"question": QUESTION}) == json.dumps({"question": QUESTION})


@pytest.mark.req("REQ-056")
@pytest.mark.parametrize("tool", UNAUDITED)
async def test_req056_model_call_after_unaudited_result_is_the_question_without_the_result(
    tool: str,
) -> None:
    summary = await _model_row(_after_tool(tool))
    assert summary == QUESTION
    assert RESULT_TEXT not in summary


@pytest.mark.parametrize("tool", AUDITED)
async def test_req055_model_call_after_audited_result_is_never_empty(tool: str) -> None:
    summary = await _model_row(_after_tool(tool))
    assert summary == RESULT_TEXT


async def test_req055_model_call_with_only_empty_ai_message_falls_back_to_the_question() -> None:
    history = [HumanMessage(QUESTION), AIMessage("")]
    assert await _model_row(history) == QUESTION


async def test_req055_question_row_of_a_resume_command_does_not_fail() -> None:
    summary = await _question_row(Command(resume="approved"))
    assert summary
