"""One LangGraph graph per question: guard, agent (ReAct loop), answer (REQ-035, REQ-072, ADR-006).

The server fixes the scope of every tool, so no tool argument names a tenant or a user. The
caller passes the checkpointer, the model and the tools, so tests need no database or provider.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from typing import Any, Literal
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler, adispatch_custom_event
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    BaseMessage,
    HumanMessage,
    RemoveMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from aiad.agent.data_blocks import wrap
from aiad.agent.prompts import LANGUAGE_NOTE, LIMIT_NOTE, STOP_MESSAGE, SYSTEM_PROMPT
from aiad.agent.sql_guard import names_sensitive_data
from aiad.agent.state import AgentState
from aiad.agent.tools.live_lookup import (
    NO_RESULT,
    UNAVAILABLE,
    forget_results,
    hide_results,
    restore_results,
)
from aiad.agent.tools.resolve_entity import ASK, NO_MATCH
from aiad.sync.factories import FACTORIES

# Sources of a data block besides the tool names: the connectors and the entity kinds.
_BLOCK_SOURCES = frozenset({*FACTORIES, "teamos", "client", "project", "person"})
# Lines the server writes itself; they stay outside the quoting (REQ-038).
_NOTES = frozenset({ASK, NO_MATCH, NO_RESULT, UNAVAILABLE})
NOT_ALLOWED = "This tool call is not allowed. Answer the question of the user without it."
# Custom event for each refused call; the audit callback writes the row (REQ-055).
TOOL_REFUSED_EVENT = "aiad_tool_refused"

# Returns a refusal text to end the turn (a cap is reached), or None to go on (REQ-060).
GuardCheck = Callable[[], Awaitable[str | None]]
# The result text for a tool call that a stopped turn left without a result, or None when the
# call means nothing without its result.
CloseCall = Callable[[Any], Awaitable[str | None]]
NOT_RUN = "This call did not run: the turn stopped first."


def _dangling_calls(messages: Sequence[AnyMessage]) -> list[AIMessage]:
    """AI messages whose tool calls got no result, left by a stopped turn."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    return [
        m
        for m in messages
        if isinstance(m, AIMessage) and any(c["id"] not in answered for c in m.tool_calls)
    ]


def _run(config: RunnableConfig) -> str:
    """The ID of this turn: two turns on one thread must not share lookup results."""
    run_id = config["configurable"].get("run_id")
    if not run_id:
        raise ValueError("the graph must run inside `turn_config`")
    return str(run_id)


@asynccontextmanager
async def turn_config(thread: str, callbacks: Sequence[BaseCallbackHandler]) -> AsyncIterator[Any]:
    """The config of one turn. Every caller that runs the graph must use it: it sets the run ID
    and drops the in-memory lookup results when the turn ends, however it ends (REQ-039)."""
    run = uuid4().hex
    try:
        yield {"configurable": {"thread_id": thread, "run_id": run}, "callbacks": list(callbacks)}
    finally:
        forget_results(run)


def _call_sql(call: Any) -> list[str]:
    """The SQL texts of a tool call: the query of run_curated_sql, the AI query of show_chart,
    and the AI queries in the steps of propose_changes. Model SQL of any tool passes the same
    check for sensitive names."""
    args = call["args"]
    found = [args.get("sql")] if call["name"] in ("run_curated_sql", "show_chart") else []
    steps = args.get("steps") if call["name"] == "propose_changes" else None
    if isinstance(steps, list):
        found += [step.get("sql") for step in steps if isinstance(step, dict)]
    return [sql for sql in found if isinstance(sql, str)]


def build_graph(
    model: BaseChatModel,
    tools: Sequence[BaseTool],
    checkpointer: BaseCheckpointSaver[Any],
    *,
    max_tool_calls: int = 8,
    guard_check: GuardCheck | None = None,
    close_call: CloseCall | None = None,
    before_model: Callable[[], Awaitable[None]] | None = None,
    before_provider: Callable[[Sequence[BaseMessage]], Awaitable[None]] | None = None,
) -> CompiledStateGraph[Any, Any, Any, Any]:
    fixed = tuple(tools)  # the tool set is fixed here; no tool result can change it
    names = frozenset(t.name for t in fixed)
    with_tools = model.bind_tools(list(fixed))
    tool_node = ToolNode(list(fixed))

    sources = _BLOCK_SOURCES | names

    def quote(m: ToolMessage) -> str:
        return wrap(str(m.name), m.tool_call_id, str(m.content), sources=sources, notes=_NOTES)

    def refusal(c: Any) -> str | None:
        """The reason the guard refuses a call, or None when the call may run."""
        if c["name"] not in names:
            return "not_in_allowlist"
        return "sensitive_sql" if any(map(names_sensitive_data, _call_sql(c))) else None

    async def closed(message: AIMessage, answered: set[str]) -> list[ToolMessage]:
        """The results that close the open calls of `message`; empty when none can be closed."""
        calls = [c for c in message.tool_calls if c["id"] not in answered]
        texts = [await close_call(c) if close_call else None for c in calls]
        if all(t is None for t in texts):
            return []
        return [
            ToolMessage(t or NOT_RUN, tool_call_id=c["id"], name=c["name"])
            for c, t in zip(calls, texts, strict=True)
        ]

    async def guard(state: AgentState) -> dict[str, Any]:
        # A stopped turn can leave a tool call without result; the provider rejects such history.
        messages = state["messages"]
        answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
        changes: list[Any] = []
        for m in _dangling_calls(messages):
            # Only the message directly before the question: a result must follow its call.
            last_before_question = len(messages) > 1 and messages[-2] is m
            results = await closed(m, answered) if last_before_question else []
            if results and isinstance(question := messages[-1], HumanMessage):
                # The question moves behind the results, so the provider accepts the order.
                again = HumanMessage(question.content)
                changes += [*results, RemoveMessage(id=str(question.id)), again]
            else:
                changes.append(RemoveMessage(id=str(m.id)))
        update: dict[str, Any] = {"tool_calls": 0, "messages": changes}
        refusal = await guard_check() if guard_check else None
        if refusal is not None:
            update["messages"].append(AIMessage(refusal))
        return update

    def after_guard(state: AgentState) -> Literal["agent", "answer"]:
        # A refusal is an AI message after the question; a normal turn still ends on the question.
        return "agent" if isinstance(state["messages"][-1], HumanMessage) else "answer"

    async def run_tools(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
        # Lookup results never reach a checkpoint; agent and answer restore them for the model.
        last = state["messages"][-1]
        if not isinstance(last, AIMessage):
            raise TypeError("the tools node runs after an AI message")
        ok = [c for c in last.tool_calls if refusal(c) is None]
        refused: list[ToolMessage] = []
        for c in last.tool_calls:
            reason = refusal(c)
            if reason is None:
                continue
            # The event holds the tool name and the reason only, never the arguments.
            await adispatch_custom_event(
                TOOL_REFUSED_EVENT, {"tool": c["name"], "reason": reason}, config=config
            )
            refused.append(
                ToolMessage(NOT_ALLOWED, tool_call_id=c["id"], name=c["name"], status="error")
            )
        ran: list[AnyMessage] = []
        if ok:
            kept = last.model_copy(update={"tool_calls": ok})
            history = [*state["messages"][:-1], kept]
            ran = (await tool_node.ainvoke({**state, "messages": history}, config))["messages"]
        # Every result reaches the model as a data block, whatever the tool returned (REQ-069).
        results = [
            m.model_copy(update={"content": quote(m)}) if isinstance(m, ToolMessage) else m
            for m in ran
        ]
        # Our own refusal is guidance, not data.
        return {"messages": hide_results([*results, *refused], _run(config))}

    async def agent(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
        history = restore_results(state["messages"], _run(config))
        if before_model:
            await before_model()  # raises to stop the turn, e.g. at the cost cap (REQ-060)
        prompt = [SystemMessage(SYSTEM_PROMPT), *history, SystemMessage(LANGUAGE_NOTE)]
        if before_provider:
            await before_provider(prompt)  # the fair-share limiter; raises to refuse (REQ-081)
        response = await with_tools.ainvoke(prompt)
        return {
            "messages": [response],
            "tool_calls": state["tool_calls"] + len(response.tool_calls),
        }

    def after_agent(state: AgentState) -> Literal["tools", "answer"]:
        last = state["messages"][-1]
        wants_tools = isinstance(last, AIMessage) and bool(last.tool_calls)
        return "tools" if wants_tools and state["tool_calls"] <= max_tool_calls else "answer"

    async def answer(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
        last = state["messages"][-1]
        if not (isinstance(last, AIMessage) and last.tool_calls):
            return {}  # the agent already wrote the answer
        # Over the call limit: drop the unrun calls and ask for an answer without tools.
        kept = [m for m in state["messages"] if m.id != last.id]
        history = restore_results(kept, _run(config))
        if before_model:
            await before_model()
        prompt = [
            SystemMessage(SYSTEM_PROMPT),
            *history,
            SystemMessage(LIMIT_NOTE),
            SystemMessage(LANGUAGE_NOTE),
        ]
        if before_provider:
            await before_provider(prompt)
        final = await model.ainvoke(prompt)
        return {"messages": [RemoveMessage(id=str(last.id)), final]}

    builder = StateGraph(AgentState)
    builder.add_node("guard", guard)
    builder.add_node("agent", agent)
    builder.add_node("tools", run_tools)
    builder.add_node("answer", answer)
    builder.add_edge(START, "guard")
    builder.add_conditional_edges("guard", after_guard)
    builder.add_conditional_edges("agent", after_agent)
    builder.add_edge("tools", "agent")
    builder.add_edge("answer", END)
    return builder.compile(checkpointer=checkpointer)


async def ask(
    graph: CompiledStateGraph[Any, Any, Any, Any],
    question: str,
    thread: str,
    *,
    callbacks: Sequence[BaseCallbackHandler] = (),
    timeout_seconds: float = 30,
) -> str:
    """Run one turn and return the answer text; at the deadline return the stop message."""
    try:
        async with turn_config(thread, callbacks) as config, asyncio.timeout(timeout_seconds):
            result = await graph.ainvoke({"messages": [HumanMessage(question)]}, config)
    except TimeoutError:
        return STOP_MESSAGE
    return str(result["messages"][-1].content)
