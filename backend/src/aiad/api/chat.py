"""Chat session endpoints and the SSE message stream (AIAD-162, REQ-035, REQ-036, REQ-040).

Management only. Sessions are private: row-level security hides another user's session, so
every foreign ID is a 404. The questions and answers live in the agent checkpointer.

A chart of an answer (the tool show_chart) lives there too. The Chat page names it by session
and chart ID: to read the rows of a chart on an AI query, and to add the chart to a dashboard.
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from dataclasses import dataclass
from typing import Annotated, Any, Self
from uuid import UUID

from fastapi import APIRouter, Path, Request, Response, status
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from starlette.background import BackgroundTask

from aiad.agent.checkpointer import thread_id
from aiad.agent.provider_gate import FIRST_CALL
from aiad.agent.stream import Graph, run_events, sse_frames, turn_sources
from aiad.agent.thread_lock import ThreadBusyError, thread_lock
from aiad.agent.tools import show_chart
from aiad.agent.tools.propose_changes import TOOL_NAME, call_changes, proposal_id
from aiad.api.ai_query import answer
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards import answer_chart, proposal
from aiad.dashboards import service as dashboards
from aiad.dashboards.changeset import AddStep, ChangeSet
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.deps import TenantSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])

TITLE_LENGTH = 60


@dataclass(frozen=True)
class Turn:
    """What one request needs from the agent: the graph and the callbacks of its question."""

    graph: Graph
    callbacks: tuple[BaseCallbackHandler, ...] = ()


# Set as app.state.chat_turns by the composition root; tests pass a fake model graph. The call is
# `factory(context)`, plus `dashboard_id=` only when the user owns the dashboard of the chat
# (the dashboard that the user asks from); a factory without the keyword keeps working.
TurnFactory = Callable[..., AbstractAsyncContextManager[Turn]]


class MessageBody(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    text: Annotated[str, Field(min_length=1, max_length=4000)]
    dashboard_id: Annotated[UUID | None, Field(alias="dashboardId")] = None


# The ID of a chart is the ID that the provider gave the tool call.
ChartId = Annotated[str, Path(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")]


class AddChartBody(BaseModel):
    """Where the chart goes: an own dashboard, or a new dashboard with `title`."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)
    dashboard_id: Annotated[UUID | None, Field(alias="dashboardId")] = None
    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.dashboard_id is None) == (self.title is None):
            raise ValueError("set exactly one of dashboardId or title")
        return self


async def _with_session(
    session_id: UUID, events: AsyncIterator[dict[str, Any]]
) -> AsyncIterator[dict[str, Any]]:
    """Name the chat session in each `widget` event: the Chat page asks for a chart by session
    and chart ID."""
    async for event in events:
        if event["event"] == "widget" and isinstance(event.get("widget"), dict):
            yield {**event, "widget": {**event["widget"], "sessionId": str(session_id)}}
        else:
            yield event


async def _with_proposals(
    graph: Graph,
    thread: str,
    session_id: UUID,
    user_id: str,
    events: AsyncIterator[dict[str, Any]],
) -> AsyncIterator[dict[str, Any]]:
    """Add the `proposal` event for a turn that paused in propose_changes, before `done`.

    The tool pauses the graph with interrupt(), so it returns no result the stream could
    forward; the pending proposal is in the checkpoint (REQ-040, REQ-042). The state is read
    only when this turn started propose_changes, so a later text-only turn on the same thread
    does not repeat an old proposal.
    """
    proposed = False
    async for event in events:
        if event["event"] == "status" and event.get("text") == TOOL_NAME:
            proposed = True
        if event["event"] == "done" and proposed:
            try:
                config: Any = {"configurable": {"thread_id": thread}}
                for pending in (await graph.aget_state(config)).interrupts:
                    parsed = proposal.parse(session_id, user_id, pending.value)
                    if parsed is not None:
                        yield {"event": "proposal", "proposal": proposal.payload(parsed)}
            except Exception as error:  # noqa: BLE001  # the stream must still end with done
                logger.error("reading the pending proposal failed: %s", type(error).__name__)
        yield event


_END = object()


async def _start_pump(frames: AsyncIterator[str], lock: AsyncExitStack) -> AsyncIterator[str] | int:
    """Run the whole turn in one task (the answer timeout binds to it) and wait for the limiter.

    Returns the `Retry-After` seconds when the first provider call is refused; the turn task is
    then closed and the lock released. Otherwise returns the body that reads the frames: the
    response may start as soon as the first provider call is granted (REQ-081).
    """
    signal: asyncio.Future[int | None] = asyncio.get_running_loop().create_future()
    queue: asyncio.Queue[object] = asyncio.Queue(maxsize=32)
    sent = False
    failure: list[Exception] = []

    def resolve() -> None:
        if not signal.done():
            signal.set_result(None)

    async def pump() -> None:
        nonlocal sent
        FIRST_CALL.set(signal)
        try:
            async for chunk in frames:
                sent = True
                await queue.put(chunk)
                resolve()
            await queue.put(_END)
        except Exception as error:  # noqa: BLE001  # the body re-raises it, as the direct path does
            failure.append(error)
            await queue.put(_END)
        finally:
            resolve()

    async def stop() -> None:
        task.cancel()
        await asyncio.wait({task})
        # Shielded: a client disconnect cancels this task, and the lock must still go.
        await asyncio.shield(lock.aclose())

    task = asyncio.create_task(pump())
    try:
        refused = await signal
        if refused is not None:
            await stop()
            return refused
        if failure and not sent:
            raise failure[0]
    except BaseException:
        await stop()
        raise

    async def body() -> AsyncIterator[str]:
        try:
            while (item := await queue.get()) is not _END:
                yield str(item)
            if failure:
                raise failure[0]
        finally:
            await stop()

    return body()


def _too_many_requests(path: str, retry_after: int) -> Response:
    response = problem(
        429,
        "Too many requests",
        "The AI assistant is busy with other requests. Try again after the Retry-After time.",
        path,
    )
    response.headers["Retry-After"] = str(retry_after)
    return response


def _json(row: Any) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "title": row.title,
        "createdAt": row.created_at.isoformat(),
        "hasPendingApproval": False,  # widget proposals arrive with their own task
    }


def _factory(request: Request) -> TurnFactory | None:
    return getattr(request.app.state, "chat_turns", None)


def _unavailable(path: str) -> Response:
    return problem(503, "Service unavailable", "The AI assistant is not configured.", path)


def _not_found(path: str) -> Response:
    return problem(404, "Not found", "The chat session does not exist.", path)


def _thread(context: TenantContext, session_id: UUID) -> str:
    return thread_id(context.tenant_id, context.user_id, str(session_id))


_SELECT = "SELECT id, title, created_at FROM app.chat_session"


async def _find(session: Any, session_id: UUID) -> Any:
    result = await session.execute(text(f"{_SELECT} WHERE id = :id"), {"id": session_id})  # noqa: S608
    return result.one_or_none()


@router.get("/api/chat/sessions", response_model=None)
async def list_sessions(context: ManagementContext, session: TenantSession) -> Response:
    rows = await session.execute(text(f"{_SELECT} ORDER BY updated_at DESC, id"))  # noqa: S608
    return JSONResponse([_json(r) for r in rows])


@router.post("/api/chat/sessions", status_code=status.HTTP_201_CREATED, response_model=None)
async def create_session(context: ManagementContext, session: TenantSession) -> Response:
    row = (
        await session.execute(
            text(
                "INSERT INTO app.chat_session (tenant_id, owner_id) VALUES (:t, :u)"
                " RETURNING id, title, created_at"
            ),
            {"t": context.tenant_id, "u": context.user_id},
        )
    ).one()
    return JSONResponse(_json(row), status_code=201)


async def _proposals(
    session: Any, context: TenantContext, session_id: UUID, state: Any
) -> dict[str, dict[str, Any]]:
    """The proposal of each propose_changes call of the thread, by call ID (REQ-040, REQ-042).

    A proposal is `pending` while the checkpoint holds it and its dashboard is still the user's;
    `approved` or `rejected` after the decision; otherwise `ended`. A call that the tool refused
    never was a proposal.
    """
    thread = state.values.get("messages", [])
    refused = {m.tool_call_id for m in thread if isinstance(m, ToolMessage) and m.status == "error"}
    calls: dict[str, ChangeSet] = {
        str(call["id"]): changes
        for message in thread
        if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call["name"] == TOOL_NAME
        and call["id"] not in refused
        and (changes := call_changes(call["args"])) is not None
    }
    if not calls:
        return {}
    parsed = (proposal.parse(session_id, context.user_id, i.value) for i in state.interrupts)
    pending = {item.id: item for item in parsed if item is not None}
    rows = await session.execute(
        text("SELECT id, status, dashboard_id FROM app.widget_proposal WHERE session_id = :s"),
        {"s": session_id},
    )
    stored = {row.id: row for row in rows}
    targets = {c.dashboard_id for c in calls.values()} | {r.dashboard_id for r in stored.values()}
    owned = await session.execute(
        text("SELECT id, title FROM app.dashboard WHERE id = ANY(:ids) AND owner_id::text = :u"),
        {"ids": [t for t in targets if t is not None], "u": context.user_id},
    )
    titles = {row.id: row.title for row in owned}
    found: dict[str, dict[str, Any]] = {}
    for call_id, changes in calls.items():
        key = proposal_id(call_id, changes)
        row = stored.get(key)
        decision = row.status if row is not None and row.status != "pending" else None
        target = changes.dashboard_id
        if key in pending and decision is None and (target is None or target in titles):
            found[call_id] = proposal.payload(pending[key])
            continue
        # An approved proposal for a new dashboard names the dashboard that Apply created.
        board = (row.dashboard_id if row is not None else None) or target
        found[call_id] = proposal.closed_payload(
            key,
            session_id,
            changes,
            status=decision or "ended",
            dashboard_id=board if board in titles else None,
            title=titles.get(board) or changes.new_title or "",
        )
    return found


@router.get("/api/chat/sessions/{session_id}", response_model=None)
async def get_session(
    session_id: UUID, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    path = request.url.path
    row = await _find(session, session_id)
    if row is None:
        return _not_found(path)
    factory = _factory(request)
    if factory is None:
        return _unavailable(path)
    config: Any = {"configurable": {"thread_id": _thread(context, session_id)}}
    async with factory(context) as turn:
        state = await turn.graph.aget_state(config)
    proposals = await _proposals(session, context, session_id, state)
    shown = show_chart.charts(state.values.get("messages", []))
    messages: list[dict[str, Any]] = []
    current: list[Any] = []  # the messages of the current turn, from its question on

    def close_turn() -> None:
        cards = [
            proposals[call["id"]]
            for message in current
            if isinstance(message, AIMessage)
            for call in message.tool_calls
            if call["id"] in proposals
        ]
        widgets = [
            {**show_chart.payload(call["id"], shown[call["id"]]), "sessionId": str(session_id)}
            for message in current
            if isinstance(message, AIMessage)
            for call in message.tool_calls
            if call["id"] in shown
        ]
        answered = bool(messages) and messages[-1]["role"] == "assistant"
        if (cards or widgets) and not answered:
            # A turn that paused on its proposal, or that stopped, has no answer text yet.
            messages.append({"role": "assistant", "text": ""})
            answered = True
        if cards:
            messages[-1]["proposals"] = cards
        if widgets:
            messages[-1]["widgets"] = widgets
        sources = turn_sources(current)
        if sources is not None and answered:
            messages[-1]["sources"] = sources
        current.clear()

    for message in state.values.get("messages", []):
        if isinstance(message, HumanMessage):
            close_turn()
            messages.append({"role": "user", "text": str(message.content)})
        else:
            current.append(message)
            if isinstance(message, AIMessage) and message.content and not message.tool_calls:
                messages.append({"role": "assistant", "text": str(message.content)})
    close_turn()
    return JSONResponse({"session": _json(row), "messages": messages})


async def _chart(
    request: Request,
    context: TenantContext,
    session: Any,
    session_id: UUID,
    chart_id: str,
) -> AddStep | Response:
    """The chart of an answer in this chat of the caller, or the answer that refuses."""
    path = request.url.path
    if await _find(session, session_id) is None:
        return _not_found(path)
    factory = _factory(request)
    if factory is None:
        return _unavailable(path)
    config: Any = {"configurable": {"thread_id": _thread(context, session_id)}}
    async with factory(context) as turn:
        state = await turn.graph.aget_state(config)
    chart = show_chart.charts(state.values.get("messages", [])).get(chart_id)
    if chart is None:
        return problem(404, "Not found", "The chart does not exist.", path)
    return chart


@router.get("/api/chat/sessions/{session_id}/charts/{chart_id}/ai-query", response_model=None)
async def chart_ai_query(
    session_id: UUID, chart_id: ChartId, request: Request, context: ManagementContext
) -> Response:
    """The rows of a chart on an AI query, read with the access of the caller (REQ-037).

    The SQL comes from the checkpoint of the caller, never from the request. The session that
    finds the chart ends before the query runs.
    """
    async with tenant_session(request.app.state.engine, context) as session:
        chart = await _chart(request, context, session, session_id, chart_id)
    if isinstance(chart, Response):
        return chart
    if chart.sql is None:
        return problem(404, "Not found", "The chart has no AI query.", request.url.path)
    return await answer(request, context, chart.sql)


@router.post(
    "/api/chat/sessions/{session_id}/charts/{chart_id}/add",
    status_code=status.HTTP_201_CREATED,
    response_model=None,
)
async def add_chart(
    session_id: UUID,
    chart_id: ChartId,
    body: AddChartBody,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
) -> Response:
    """Add the chart of an answer to an own dashboard, or to a new one (REQ-035, REQ-043).

    The request names the chart and the target only. The spec and the SQL come from the
    checkpoint of the caller.
    """
    path = request.url.path
    chart = await _chart(request, context, session, session_id, chart_id)
    if isinstance(chart, Response):
        return chart
    who = dashboards.Caller(context.tenant_id, context.user_id)
    try:
        added = await answer_chart.add_to_dashboard(
            session, who, chart_id, chart, dashboard_id=body.dashboard_id, title=body.title
        )
    except dashboards.NotFoundError:
        return problem(404, "Not found", "The dashboard does not exist.", path)
    except dashboards.ReadOnlyError:
        return problem(403, "Forbidden", "This dashboard is shared with you view-only.", path)
    except dashboards.InvalidInputError as error:
        return problem(422, "Unprocessable content", str(error), path)
    return JSONResponse(added, status_code=201)


@router.delete("/api/chat/sessions/{session_id}", response_model=None)
async def delete_session(
    session_id: UUID, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    if await _find(session, session_id) is None:
        return _not_found(request.url.path)
    factory = _factory(request)
    if factory is not None:
        async with factory(context) as turn:
            saver: Any = turn.graph.checkpointer
            await saver.adelete_thread(_thread(context, session_id))
    await session.execute(text("DELETE FROM app.chat_session WHERE id = :id"), {"id": session_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/api/chat/sessions/{session_id}/messages", response_model=None)
async def post_message(
    session_id: UUID,
    body: MessageBody,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
) -> Response:
    path = request.url.path
    if await _find(session, session_id) is None:
        return _not_found(path)
    factory = _factory(request)
    if factory is None:
        return _unavailable(path)
    # A dashboard the user owns is the hint for propose_changes; a shared one gives no hint.
    proposing: UUID | None = None
    if body.dashboard_id is not None:
        who = dashboards.Caller(context.tenant_id, context.user_id)
        try:
            dashboard = await dashboards._find(session, who, body.dashboard_id)  # noqa: SLF001
        except dashboards.NotFoundError:
            return problem(404, "Not found", "The dashboard does not exist.", path)
        proposing = body.dashboard_id if dashboard.own else None
    # Before the stream starts: an error inside the stream cannot become a 429.
    await request.app.state.cap_guard.ensure_under_cap(context)
    thread = _thread(context, session_id)
    # One graph run per thread: a resume of a decided proposal may hold the lock (AIAD-312).
    lock = AsyncExitStack()
    try:
        await lock.enter_async_context(
            thread_lock(request.app.state.engine, thread, wait_seconds=0)
        )
    except ThreadBusyError:
        return problem(
            409,
            "Chat busy",
            "An earlier answer in this chat is still running. Send your message again in a moment.",
            path,
        )
    try:
        await session.execute(
            text(
                "UPDATE app.chat_session SET updated_at = now(),"
                " title = CASE WHEN title = '' THEN :title ELSE title END WHERE id = :id"
            ),
            {"id": session_id, "title": body.text[:TITLE_LENGTH]},
        )
    except BaseException:
        await lock.aclose()
        raise
    settings = request.app.state.settings
    timeout = settings.ai_answer_timeout_seconds
    gate = settings.ai_provider_tpm_limit is not None

    async def turn_frames() -> AsyncIterator[str]:
        opened = factory(context, dashboard_id=proposing) if proposing else factory(context)
        async with opened as turn:
            events = run_events(
                turn.graph, body.text, thread, callbacks=turn.callbacks, timeout_seconds=timeout
            )
            charted = _with_session(session_id, events)
            framed = _with_proposals(turn.graph, thread, session_id, context.user_id, charted)
            async for chunk in sse_frames(framed):
                yield chunk

    async def stream() -> AsyncIterator[str]:
        try:
            async for chunk in turn_frames():
                yield chunk
        finally:
            # Shielded: a client disconnect cancels this task, and the lock must still go.
            await asyncio.shield(lock.aclose())

    body_frames = stream()
    if gate:
        pumped = await _start_pump(turn_frames(), lock)
        if isinstance(pumped, int):
            return _too_many_requests(path, pumped)
        body_frames = pumped
    # The task closes the lock when the response never starts (the generator never runs).
    return StreamingResponse(
        body_frames,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        background=BackgroundTask(lock.aclose),
    )
