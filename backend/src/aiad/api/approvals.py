"""Widget approvals: list pending proposals, approve or reject (AIAD-176, REQ-043, REQ-055).

Management only. The agent pauses on `propose_widget`; the pending proposal lives in the agent
checkpoint of the proposing user. Here the API copies it to app.widget_proposal, checks the
decision against the proposing user and the spec hash, writes the widget as aiad_app, and resumes
the paused graph with the decision.
"""

import asyncio
import logging
import re
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.checkpointer import thread_id
from aiad.agent.graph import turn_config
from aiad.agent.tools.propose_widget import spec_hash
from aiad.api.chat import TurnFactory
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards import apply, service
from aiad.dashboards.spec import WidgetSpec
from aiad.tenancy.context import TenantContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(tags=["approvals"])
logger = logging.getLogger(__name__)

MAX_SESSIONS = 50
_HASH = re.compile(r"[0-9a-f]{64}")
RESUME_SECONDS = 30


class ApproveBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    specHash: str = Field(min_length=1, max_length=128)  # noqa: N815
    dashboardId: UUID | None = None  # noqa: N815


def _factory(request: Request) -> TurnFactory | None:
    return getattr(request.app.state, "chat_turns", None)


def _who(context: TenantContext) -> service.Caller:
    return service.Caller(context.tenant_id, context.user_id)


def _uuid(value: Any) -> UUID | None:
    try:
        return UUID(str(value)) if value is not None else None
    except ValueError:
        return None


def _parse(session_id: UUID, user_id: str, value: Any) -> apply.Pending | None:
    """One interrupt value to a proposal; anything malformed or foreign is skipped."""
    proposal = value.get("proposal") if isinstance(value, dict) else None
    if not isinstance(proposal, dict) or proposal.get("user_id") != user_id:
        return None
    proposal_id, dashboard_id = _uuid(proposal.get("id")), _uuid(proposal.get("dashboard_id"))
    if proposal_id is None or dashboard_id is None:
        return None
    try:
        spec = WidgetSpec.model_validate(proposal.get("spec"))
    except ValidationError:
        return None
    digest = proposal.get("spec_hash")
    if not isinstance(digest, str) or not _HASH.fullmatch(digest) or digest != spec_hash(spec):
        return None
    return apply.Pending(
        proposal_id,
        session_id,
        dashboard_id,
        _uuid(proposal.get("target_widget_id")),
        spec,
        digest,
    )


async def _checkpoint_proposals(
    factory: TurnFactory, context: TenantContext, session: AsyncSession
) -> list[apply.Pending]:
    rows = await session.execute(
        text("SELECT id FROM app.chat_session ORDER BY updated_at DESC, id LIMIT :n"),
        {"n": MAX_SESSIONS},
    )
    found: list[apply.Pending] = []
    async with factory(context) as turn:
        for session_id in rows.scalars():
            thread = thread_id(context.tenant_id, context.user_id, str(session_id))
            config: Any = {"configurable": {"thread_id": thread}}
            state = await turn.graph.aget_state(config)
            for task in state.tasks:
                for interrupt in task.interrupts:
                    parsed = _parse(session_id, context.user_id, interrupt.value)
                    if parsed is not None:
                        found.append(parsed)
    return found


class ResumeError(Exception):
    """The paused graph did not resume; the request must roll back."""


async def _resume(
    factory: TurnFactory, context: TenantContext, session_id: UUID, approved: bool
) -> None:
    thread = thread_id(context.tenant_id, context.user_id, str(session_id))
    try:
        async with factory(context) as turn, turn_config(thread, turn.callbacks) as config:
            async with asyncio.timeout(RESUME_SECONDS):
                await turn.graph.ainvoke(Command(resume={"approved": approved}), config)
    except Exception as error:
        # Raised out of the request: the transaction rolls back, so the proposal stays pending.
        logger.error("approval resume failed: %s", type(error).__name__)
        raise ResumeError from error


@router.get("/api/approvals", response_model=None)
async def list_approvals(
    request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    who, factory = _who(context), _factory(request)
    if factory is not None:
        await apply.register(session, who, await _checkpoint_proposals(factory, context, session))
    return JSONResponse(await apply.list_pending(session, who))


async def _load(
    request: Request, context: TenantContext, session: AsyncSession, proposal_id: UUID
) -> Any:
    """The proposal row; a proposal of the caller that the table lacks is registered first."""
    row = await apply.find(session, proposal_id)
    factory = _factory(request)
    if row is None and factory is not None:
        found = await _checkpoint_proposals(factory, context, session)
        await apply.register(session, _who(context), found)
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


@router.post("/api/approvals/{proposal_id}/approve", response_model=None)
async def approve(
    proposal_id: UUID,
    body: ApproveBody,
    request: Request,
    context: ManagementContext,
    session: TenantSession,
) -> Response:
    path = request.url.path
    factory = _factory(request)
    if factory is None:
        return problem(503, "Service unavailable", "The AI assistant is not configured.", path)
    row = await _load(request, context, session, proposal_id)
    if row is None:
        return problem(404, "Not found", "The proposal does not exist.", path)
    try:
        widget = await apply.approve(session, _who(context), row, body.specHash, body.dashboardId)
    except _REFUSALS as error:
        return _refused(path, error)
    await _resume(factory, context, row.session_id, True)
    return JSONResponse(widget)


@router.post("/api/approvals/{proposal_id}/reject", response_model=None)
async def reject(
    proposal_id: UUID, request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    path = request.url.path
    factory = _factory(request)
    if factory is None:
        return problem(503, "Service unavailable", "The AI assistant is not configured.", path)
    row = await _load(request, context, session, proposal_id)
    if row is None:
        return problem(404, "Not found", "The proposal does not exist.", path)
    try:
        await apply.reject(session, _who(context), row)
    except _REFUSALS as error:
        return _refused(path, error)
    await _resume(factory, context, row.session_id, False)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
