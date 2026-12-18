"""Approvals: list and preview pending proposals, approve or reject (REQ-042, REQ-043, REQ-055).

Management only. The agent pauses on `propose_changes`; the pending proposal lives in the agent
checkpoint of the proposing user. List and preview read it. Approve and reject store it in
app.widget_proposal, check the decision against the proposing user and the hash, and commit the
decision (claim, writes as aiad_app, audit row, `agent.resume` job) in one transaction.
They do not run the graph; the worker resumes the paused turn from the job (AIAD-309, AIAD-312).
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Path, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.checkpointer import thread_id
from aiad.api.ai_query import answer
from aiad.api.chat import TurnFactory
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards import apply, proposal, service
from aiad.dashboards.changeset import MAX_STEPS
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.deps import TenantSession

router = APIRouter(tags=["approvals"])

MAX_SESSIONS = 50


class ApproveBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hash: str = Field(min_length=1, max_length=128)


def _factory(request: Request) -> TurnFactory | None:
    return getattr(request.app.state, "chat_turns", None)


def _who(context: TenantContext) -> service.Caller:
    return service.Caller(context.tenant_id, context.user_id)


async def _scan(
    factory: TurnFactory,
    context: TenantContext,
    session: AsyncSession,
    only: UUID | None = None,
) -> list[proposal.Pending]:
    """Read the pending interrupts of the 50 most recently used chat sessions of the user.

    Older sessions are not scanned: a proposal there is neither listed nor found by id, unless
    the caller names its session with `only` (the user sees only own sessions).
    """
    rows = await session.execute(
        text(
            "SELECT id FROM app.chat_session WHERE CAST(:only AS uuid) IS NULL OR id = :only"
            " ORDER BY updated_at DESC, id LIMIT :n"
        ),
        {"n": MAX_SESSIONS, "only": only},
    )
    found: list[proposal.Pending] = []
    async with factory(context) as turn:
        for session_id in rows.scalars():
            thread = thread_id(context.tenant_id, context.user_id, str(session_id))
            config: Any = {"configurable": {"thread_id": thread}}
            state = await turn.graph.aget_state(config)
            for task in state.tasks:
                for interrupt in task.interrupts:
                    parsed = proposal.parse(session_id, context.user_id, interrupt.value)
                    if parsed is not None:
                        found.append(parsed)
    return found


@router.get("/api/approvals", response_model=None)
async def list_approvals(
    request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    """Pending proposals of the user, read from the checkpoints of their 50 latest chat sessions.

    This changes no state. The approve and reject calls store the proposal they decide.
    """
    factory = _factory(request)
    found = [] if factory is None else await _scan(factory, context, session)
    return JSONResponse(await apply.list_pending(session, _who(context), found))


async def _load(
    request: Request, context: TenantContext, session: AsyncSession, proposal_id: UUID
) -> Any:
    """The proposal row; a proposal of the caller that the table lacks is stored first."""
    row = await apply.find(session, proposal_id)
    factory = _factory(request)
    if row is None and factory is not None:
        for item in await _scan(factory, context, session):
            if item.id == proposal_id:
                await apply.register(session, _who(context), item)
        row = await apply.find(session, proposal_id)
    return row


def _refused(path: str, error: Exception) -> Response:
    if isinstance(error, apply.NotYourProposalError):
        return problem(403, "Forbidden", "The proposal belongs to another user.", path)
    if isinstance(error, apply.ProposalStateError):
        return problem(409, "Conflict", str(error), path)
    if isinstance(error, service.ReadOnlyError):
        return problem(403, "Forbidden", "You cannot change this dashboard.", path)
    return problem(404, "Not found", "The dashboard or widget does not exist.", path)


_REFUSALS = (
    apply.NotYourProposalError,
    apply.ProposalStateError,
    service.ReadOnlyError,
    service.NotFoundError,
)


async def _pending(
    request: Request,
    context: TenantContext,
    session: AsyncSession,
    proposal_id: UUID,
    session_id: UUID | None,
) -> proposal.Pending | Response:
    """The pending proposal of the caller from the checkpoint, or the answer that refuses it."""
    path = request.url.path
    factory = _factory(request)
    found = [] if factory is None else await _scan(factory, context, session, session_id)
    item = next((c for c in found if c.id == proposal_id), None)
    row = await apply.find(session, proposal_id)
    if row is not None and str(row.user_id) != context.user_id:
        return _refused(path, apply.NotYourProposalError())
    if row is not None and row.status != "pending":
        return problem(409, "Conflict", "The proposal was already decided.", path)
    if item is None:
        return problem(404, "Not found", "The proposal does not exist.", path)
    return item


@router.get("/api/approvals/{proposal_id}/preview", response_model=None)
async def preview(
    proposal_id: UUID,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
    sessionId: UUID | None = None,  # noqa: N803
) -> Response:
    """The dashboard as the pending proposal will make it. This changes no state (REQ-042)."""
    item = await _pending(request, context, session, proposal_id, sessionId)
    if isinstance(item, Response):
        return item
    try:
        return JSONResponse(await apply.preview(session, _who(context), item))
    except _REFUSALS as error:
        return _refused(request.url.path, error)


@router.get("/api/approvals/{proposal_id}/steps/{index}/ai-query", response_model=None)
async def step_ai_query(
    proposal_id: UUID,
    index: Annotated[int, Path(ge=0, lt=MAX_STEPS)],
    request: Request,
    context: ManagementContext,
    sessionId: UUID | None = None,  # noqa: N803
) -> Response:
    """The rows of the AI query of one step of a pending proposal, for the preview (REQ-042).

    The SQL comes from the checkpoint of the caller, never from the request. The session that
    finds the proposal ends before the query runs.
    """
    async with tenant_session(request.app.state.engine, context) as session:
        item = await _pending(request, context, session, proposal_id, sessionId)
    if isinstance(item, Response):
        return item
    steps = item.changes.steps
    sql = getattr(steps[index], "sql", None) if index < len(steps) else None
    if sql is None:
        return problem(404, "Not found", "The step has no AI query.", request.url.path)
    return await answer(request, context, sql)


@router.post("/api/approvals/{proposal_id}/approve", response_model=None)
async def approve(
    proposal_id: UUID,
    body: ApproveBody,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
) -> Response:
    path = request.url.path
    row = await _load(request, context, session, proposal_id)
    if row is None:
        return problem(404, "Not found", "The proposal does not exist.", path)
    try:
        dashboard = await apply.approve(session, _who(context), row, body.hash)
    except ValidationError:
        return problem(422, "Unprocessable content", "The stored proposal is not valid.", path)
    except _REFUSALS as error:
        return _refused(path, error)
    return JSONResponse(dashboard)


@router.post("/api/approvals/{proposal_id}/reject", response_model=None)
async def reject(
    proposal_id: UUID, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    path = request.url.path
    row = await _load(request, context, session, proposal_id)
    if row is None:
        return problem(404, "Not found", "The proposal does not exist.", path)
    try:
        await apply.reject(session, _who(context), row)
    except _REFUSALS as error:
        return _refused(path, error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
