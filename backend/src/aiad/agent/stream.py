"""Turn one agent run into chat events and server-sent-event frames (REQ-035, REQ-036, REQ-072).

Events: status (a tool starts), token (answer text), widget, proposal, sources, error, done.
A tool may return a JSON object with the keys `metric` (key, version, draft), `freshness`,
`widget` or `proposal`; the stream turns them into the matching events and into `sources`.
`sources` always comes before `done` when the answer used a tool.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph

from aiad.agent.data_blocks import block_bodies
from aiad.agent.fair_share import FairShareExceeded
from aiad.agent.graph import NOT_ALLOWED, turn_config
from aiad.agent.prompts import STOP_MESSAGE
from aiad.agent.provider_gate import retry_after_seconds
from aiad.audit.callback import SQL_TOOLS

Event = dict[str, Any]
Graph = CompiledStateGraph[Any, Any, Any, Any]

logger = logging.getLogger(__name__)

HEARTBEAT_SECONDS = 10.0
_FAILURE_MESSAGE = "The answer failed. Please try again."
FAIR_SHARE_CODE = "fair_share_exceeded"
FAIR_SHARE_MESSAGE = "The AI assistant is busy with other requests. Please try again shortly."


def frame(event: Event) -> str:
    """One SSE frame; the event name repeats in the data so a client needs one parser."""
    return f"event: {event['event']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


def _tool_result(output: Any) -> dict[str, Any]:
    try:
        parsed = json.loads(str(getattr(output, "content", output)))
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


class _Collector:
    """Gathers what the answer used, for the `sources` event."""

    def __init__(self) -> None:
        self.metrics: list[Any] = []
        self.freshness: list[Any] = []
        self.queries: list[str] = []
        self.tool_calls: list[str] = []

    def started(self, name: str, args: Any) -> None:
        self.tool_calls.append(name)
        if name in SQL_TOOLS:
            self.queries.append(json.dumps(args, default=str, ensure_ascii=False))

    def finished(self, result: dict[str, Any]) -> None:
        metric = result.get("metric")
        if isinstance(metric, dict):
            self.metrics.append(metric)
        elif isinstance(metric, str):
            # `get_metric` returns the key and the definition fields at the top level.
            self.metrics.append(
                {
                    "key": metric,
                    "version": result.get("definitionVersion"),
                    "draft": result.get("draftDefinition") is True,
                }
            )
        if isinstance(result.get("freshness"), list):
            self.freshness.extend(result["freshness"])

    def event(self) -> Event:
        return {
            "event": "sources",
            "sources": {
                "metrics": self.metrics,
                "freshness": self.freshness,
                "queries": self.queries,
                "toolCalls": self.tool_calls,
            },
        }


def turn_sources(messages: Sequence[BaseMessage]) -> dict[str, Any] | None:
    """The `sources` of one saved turn, in the shape of the streamed event; None if no tool ran."""
    collector = _Collector()
    # A refused call never ran, so the live stream leaves it out; so does the history.
    refused = {
        m.tool_call_id for m in messages if isinstance(m, ToolMessage) and m.content == NOT_ALLOWED
    }
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["id"] not in refused:
                    collector.started(call["name"], call["args"])
        elif isinstance(message, ToolMessage) and message.tool_call_id not in refused:
            # The checkpoint holds the result as the tool's own data block, not as raw output.
            for body in block_bodies(str(message.content), source=message.name):
                collector.finished(body)
    return collector.event()["sources"] if collector.tool_calls else None


async def _events(graph: Graph, question: str, config: Any) -> AsyncIterator[Event]:
    sources = _Collector()
    streamed: set[str] = set()
    async for item in graph.astream_events(
        {"messages": [HumanMessage(question)]}, config, version="v2"
    ):
        kind, data = item["event"], item["data"]
        if kind == "on_tool_start":
            sources.started(item["name"], data.get("input"))
            yield {"event": "status", "text": item["name"]}
        elif kind == "on_tool_end":
            result = _tool_result(data.get("output"))
            sources.finished(result)
            for key in ("widget", "proposal"):
                if key in result:
                    yield {"event": key, key: result[key]}
        elif kind == "on_chat_model_stream":
            chunk = data["chunk"]
            if isinstance(chunk.content, str) and chunk.content and not chunk.tool_call_chunks:
                streamed.add(item["run_id"])
                yield {"event": "token", "text": chunk.content}
        elif kind == "on_chat_model_end" and item["run_id"] not in streamed:
            # A model that does not stream returns the whole answer at once.
            message = data["output"]
            if isinstance(message.content, str) and message.content and not message.tool_calls:
                yield {"event": "token", "text": message.content}
    if sources.tool_calls:
        yield sources.event()


async def run_events(
    graph: Graph,
    question: str,
    thread: str,
    *,
    callbacks: Sequence[BaseCallbackHandler] = (),
    timeout_seconds: float = 30,
) -> AsyncIterator[Event]:
    """Yield the events of one turn, ending with `done`; a deadline or failure adds `error`."""
    try:
        async with turn_config(thread, callbacks) as config, asyncio.timeout(timeout_seconds):
            async for event in _events(graph, question, config):
                yield event
    except TimeoutError:
        yield {"event": "error", "text": STOP_MESSAGE}
    except FairShareExceeded as error:
        # The fair-share limiter refused a provider call (REQ-081); the API turns a refusal
        # before the first event into a plain 429 with Retry-After.
        yield {
            "event": "error",
            "text": FAIR_SHARE_MESSAGE,
            "code": FAIR_SHARE_CODE,
            "retryAfter": retry_after_seconds(error),
        }
    except Exception as error:  # noqa: BLE001  # the client gets a clear error, not a broken stream
        # The class name only: an exception text can carry question or answer data.
        logger.error("chat turn failed: %s", type(error).__name__)
        yield {"event": "error", "text": _FAILURE_MESSAGE}
    yield {"event": "done"}


async def sse_frames(
    events: AsyncIterator[Event], heartbeat_seconds: float = HEARTBEAT_SECONDS
) -> AsyncIterator[str]:
    """Frame the events and add a comment heartbeat while the agent is silent."""
    queue: asyncio.Queue[Event | None] = asyncio.Queue()

    async def pump() -> None:
        try:
            async for event in events:
                await queue.put(event)
        finally:
            await queue.put(None)

    task = asyncio.create_task(pump())
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), heartbeat_seconds)
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            if event is None:
                return
            yield frame(event)
    finally:
        task.cancel()
        # Wait until the turn generators are closed in their own task.
        await asyncio.wait({task})
