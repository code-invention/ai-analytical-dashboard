"""LangGraph callback that audits one question: one row per question, model call, tool call
and SQL query, failed and stopped steps included (REQ-055, ADR-006).

Only model_call rows carry tokens and cost, so a sum over a tenant (REQ-059, REQ-060) counts
each token once. Create one callback per question. If an audit write fails, the run fails: an
answer without an audit trail must not reach the user.
"""

import asyncio
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import LLMResult

from aiad.agent.tools.live_lookup import LOOKUP_TOOLS
from aiad.audit.writer import MAX_SUMMARY, AuditEvent, AuditWriter, Status, StepType

# Tools whose call is a SQL query: audited as step type `sql`, not `tool_call`.
SQL_TOOLS = frozenset({"run_curated_sql"})

# Tools whose result text never enters an audit summary: it holds personal source text or
# knowledge text or uploaded rows. The tool_call row still records the tool name, time and status.
UNAUDITED_RESULTS = LOOKUP_TOOLS | frozenset(
    {"search_knowledge", "resolve_entity", "query_dataset"}
)

# The model chooses the name of a refused call, so it is untrusted text.
_TOOL_NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")
_REFUSAL_REASONS = frozenset({"not_in_allowlist", "sensitive_sql"})

CostFn = Callable[[str, int, int], Decimal]


@dataclass
class _Open:
    started: float
    step_type: StepType
    tool_name: str | None
    summary: str


def _summarize(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str, ensure_ascii=False)
    return text[:MAX_SUMMARY]


def _question_text(inputs: object) -> str:
    """The text of the user's question: the last human message of the root input, not the repr
    of the message objects. Any other input shape is kept as it was (json)."""
    messages = inputs.get("messages") if isinstance(inputs, dict) else None
    if isinstance(messages, list):
        for m in reversed(messages):
            if isinstance(m, HumanMessage) and m.content:
                return _summarize(m.content)
    return _summarize(inputs)


def _last_summarizable(messages: list[BaseMessage]) -> Any:
    """The last message with text that is not a result of an unaudited tool (live lookup,
    knowledge search, entity resolution): those hold personal or source text. A system message
    is a fixed note of the agent (such as the language note), never what the user or a tool said.
    An AI message without text (a tool-call request) is skipped, so a model call after a tool
    call still shows the question, never an empty summary."""
    for m in reversed(messages):
        if isinstance(m, SystemMessage) or not m.content:
            continue
        if isinstance(m, ToolMessage) and m.name in UNAUDITED_RESULTS:
            continue
        return m.content
    return ""


def _status(error: BaseException) -> Status:
    return "stopped" if isinstance(error, asyncio.CancelledError) else "failed"


def _usage(response: LLMResult) -> tuple[int, int]:
    for generations in response.generations:
        for generation in generations:
            usage = getattr(getattr(generation, "message", None), "usage_metadata", None)
            if usage:
                return int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
    raw = (response.llm_output or {}).get("token_usage") or {}
    return int(raw.get("prompt_tokens", 0)), int(raw.get("completion_tokens", 0))


class AuditCallback(AsyncCallbackHandler):
    raise_error = True

    def __init__(
        self,
        writer: AuditWriter,
        cost_usd: CostFn,
        tenant_id: str,
        user_id: str,
        request_id: str | None = None,
    ) -> None:
        self._writer = writer
        self._cost_usd = cost_usd
        self._tenant_id = tenant_id
        self._user_id = user_id
        self._request_id = request_id
        self._open: dict[UUID, _Open] = {}
        self._models: dict[UUID, str] = {}
        self._root: UUID | None = None

    def _begin(
        self, run_id: UUID, step_type: StepType, summary: str, tool_name: str | None = None
    ) -> None:
        self._open[run_id] = _Open(time.monotonic(), step_type, tool_name, summary)

    async def _finish(
        self,
        run_id: UUID,
        status: Status,
        tokens: tuple[int, int] = (0, 0),
        cost: Decimal = Decimal(0),
    ) -> None:
        step = self._open.pop(run_id, None)
        if step is None:
            return
        event = AuditEvent(
            tenant_id=self._tenant_id,
            user_id=self._user_id,
            request_id=self._request_id,
            step_type=step.step_type,
            tool_name=step.tool_name,
            input_summary=step.summary,
            tokens_in=tokens[0],
            tokens_out=tokens[1],
            cost_usd=cost,
            duration_ms=int((time.monotonic() - step.started) * 1000),
            status=status,
        )
        # Shielded: a stopped (cancelled) answer still writes its row.
        await asyncio.shield(self._writer.write(event))

    async def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> None:
        if parent_run_id is None and self._root is None:
            self._root = run_id
            self._begin(run_id, "question", _question_text(inputs))

    async def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
        await self._finish(run_id, "ok")

    async def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._finish(run_id, _status(error))

    async def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        model = str((kwargs.get("invocation_params") or {}).get("model") or "unknown")
        self._models[run_id] = model
        last = _last_summarizable(messages[-1]) if messages else ""
        self._begin(run_id, "model_call", _summarize(last), model)

    async def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        tokens = _usage(response)
        model = self._models.pop(run_id, "unknown")
        await self._finish(run_id, "ok", tokens, self._cost_usd(model, *tokens))

    async def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        self._models.pop(run_id, None)
        await self._finish(run_id, _status(error))

    async def on_tool_start(
        self,
        serialized: dict[str, Any] | None,
        input_str: str,
        *,
        run_id: UUID,
        inputs: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        name = str(kwargs.get("name") or (serialized or {}).get("name") or "unknown")
        step_type: StepType = "sql" if name in SQL_TOOLS else "tool_call"
        summary = _summarize(inputs if inputs is not None else input_str)
        self._begin(run_id, step_type, summary, name)

    async def on_tool_end(self, output: Any, *, run_id: UUID, **kwargs: Any) -> None:
        await self._finish(run_id, "ok")

    async def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._finish(run_id, _status(error))

    async def on_custom_event(self, name: str, data: Any, *, run_id: UUID, **kwargs: Any) -> None:
        """One failed row per tool call that the agent guard refused. The summary is a fixed
        marker: no argument, so no refused SQL text, reaches the audit log."""
        if name != "aiad_tool_refused":
            return
        reason = str(data.get("reason"))
        if reason not in _REFUSAL_REASONS:
            raise ValueError("unknown refusal reason")
        tool = str(data.get("tool"))
        step_type: StepType = "sql" if reason == "sensitive_sql" else "tool_call"
        event = AuditEvent(
            tenant_id=self._tenant_id,
            user_id=self._user_id,
            request_id=self._request_id,
            step_type=step_type,
            tool_name=tool if _TOOL_NAME.fullmatch(tool) else "unknown",
            input_summary=f"refused:{reason}",
            status="failed",
        )
        await asyncio.shield(self._writer.write(event))
