"""Widget approvals: list pending proposals, approve or reject (AIAD-176, REQ-043, REQ-055).

Management only. The agent pauses on `propose_widget`; the pending proposal lives in the agent
checkpoint of the proposing user. List reads it. Approve and reject store it in
app.widget_proposal, check the decision against the proposing user and the spec hash, and commit
the decision (claim, widget write as aiad_app, audit row, `agent.resume` job) in one transaction.
They do not run the graph; the worker resumes the paused turn from the job (AIAD-309, AIAD-312).
"""

import re
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.checkpointer import thread_id
from aiad.agent.tools.propose_widget import spec_hash
from aiad.api.chat import TurnFactory
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards import apply, service
from aiad.dashboards.spec import WidgetSpec
from aiad.tenancy.context import TenantContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(tags=["approvals"])

MAX_SESSIONS = 50
_HASH = re.compile(r"[0-9a-f]{64}")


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


async def _scan(
    factory: TurnFactory, context: TenantContext, session: AsyncSession
) -> list[apply.Pending]:
    """Read the pending interrupts of the 50 most recently used chat sessions of the user.

    Older sessions are not scanned: a proposal there is neither listed nor found by id.
    """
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
        widget = await apply.approve(session, _who(context), row, body.specHash, body.dashboardId)
    except ValidationError:
        return problem(422, "Unprocessable content", "The stored spec is not valid.", path)
    except _REFUSALS as error:
        return _refused(path, error)
    return JSONResponse(widget)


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
