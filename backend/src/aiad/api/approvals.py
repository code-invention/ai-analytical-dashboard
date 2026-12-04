"""Widget approvals: list pending proposals, approve or reject (AIAD-176, REQ-043, REQ-055).

Management only. The agent pauses on `propose_widget`; the pending proposal lives in the agent
checkpoint of the proposing user. Here the API copies it to app.widget_proposal, checks the
decision against the proposing user and the spec hash, and writes the widget as aiad_app. The
decision commits first; then a background task resumes the paused graph (the checkpointer commits
on its own, so the two cannot share one transaction). A failed resume is retried from GET.
"""

import asyncio
import logging
import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

from aiad.agent.checkpointer import thread_id
from aiad.agent.graph import turn_config
from aiad.agent.guard import CapReachedError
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
# A decision younger than this may still be resuming in its own request; retry only after it.
RETRY_GRACE_SECONDS = 60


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


@dataclass(frozen=True)
class Plan:
    """One graph to resume: its session, the dashboard to bind the tool to, and the decision
    (None continues a graph whose interrupt was already consumed)."""

    session_id: UUID
    dashboard_id: UUID
    approved: bool | None


@dataclass(frozen=True)
class Scan:
    proposals: list[apply.Pending]
    # Sessions whose graph has not finished; the value tells whether it waits on an interrupt.
    unfinished: dict[UUID, bool]


async def _scan(factory: TurnFactory, context: TenantContext, session: AsyncSession) -> Scan:
    """Read the pending interrupts of the 50 most recently used chat sessions of the user.

    Older sessions are not scanned: a proposal there is neither listed nor retried.
    """
    rows = await session.execute(
        text("SELECT id FROM app.chat_session ORDER BY updated_at DESC, id LIMIT :n"),
        {"n": MAX_SESSIONS},
    )
    found: list[apply.Pending] = []
    unfinished: dict[UUID, bool] = {}
    async with factory(context) as turn:
        for session_id in rows.scalars():
            thread = thread_id(context.tenant_id, context.user_id, str(session_id))
            config: Any = {"configurable": {"thread_id": thread}}
            state = await turn.graph.aget_state(config)
            interrupts = [i for task in state.tasks for i in task.interrupts]
            if state.next:
                unfinished[session_id] = bool(interrupts)
            for interrupt in interrupts:
                parsed = _parse(session_id, context.user_id, interrupt.value)
                if parsed is not None:
                    found.append(parsed)
    return Scan(found, unfinished)


async def _resume_all(factory: TurnFactory, context: TenantContext, plans: list[Plan]) -> None:
    """Resume graphs after the decision is committed. A failure is logged and retried later:
    the committed decision stays, and the next GET /api/approvals finds the unfinished graph."""
    for plan in plans:
        thread = thread_id(context.tenant_id, context.user_id, str(plan.session_id))
        # None continues a graph whose interrupt was consumed but whose next step failed.
        payload: Any = (
            None if plan.approved is None else Command(resume={"approved": plan.approved})
        )
        try:
            # The dashboard binds propose_widget: the resumed tool call needs it.
            opened = factory(context, dashboard_id=plan.dashboard_id)
            async with opened as turn, turn_config(thread, turn.callbacks) as config:
                async with asyncio.timeout(RESUME_SECONDS):
                    await turn.graph.ainvoke(payload, config)
        except Exception as error:  # noqa: BLE001  # the decision is already committed
            logger.error("approval resume failed: %s", type(error).__name__)


async def _stale_plans(session: AsyncSession, who: service.Caller, scan: Scan) -> list[Plan]:
    """Decided proposals whose graph is still unfinished, and how to finish it."""
    if not scan.unfinished:
        return []
    rows = await session.execute(
        text(
            "SELECT id, session_id, dashboard_id, status FROM app.widget_proposal"
            " WHERE user_id::text = :u"
            " AND status <> 'pending' AND session_id = ANY(:ids)"
            " AND decided_at < now() - make_interval(secs => :grace) ORDER BY decided_at"
        ),
        {"u": who.user_id, "ids": list(scan.unfinished), "grace": RETRY_GRACE_SECONDS},
    )
    decided = {r.id: r for r in rows}
    plans: list[Plan] = []
    for session_id, interrupted in scan.unfinished.items():
        if interrupted:
            hit = next(
                (
                    decided[p.id]
                    for p in scan.proposals
                    if p.session_id == session_id and p.id in decided
                ),
                None,
            )
            if hit is not None:
                plans.append(Plan(session_id, hit.dashboard_id, hit.status == "approved"))
        else:
            hit = next((r for r in decided.values() if r.session_id == session_id), None)
            if hit is not None:
                plans.append(Plan(session_id, hit.dashboard_id, None))
    return plans


@router.get("/api/approvals", response_model=None)
async def list_approvals(
    request: Request, context: ManagementContext, session: TenantSession
) -> Response:
    """Pending proposals of the user.

    A GET has side effects: it copies new interrupts from the checkpoints of the 50 most recent
    chat sessions into app.widget_proposal, and it schedules the retry of a decided proposal whose
    graph never finished (skipped while the monthly cap is reached).
    """
    who, factory = _who(context), _factory(request)
    task = None
    if factory is not None:
        scan = await _scan(factory, context, session)
        await apply.register(session, who, scan.proposals)
        plans = await _stale_plans(session, who, scan)
        if plans and not await _capped(request, context):
            task = BackgroundTask(_resume_all, factory, context, plans)
    return JSONResponse(await apply.list_pending(session, who), background=task)


async def _load(
    request: Request, context: TenantContext, session: AsyncSession, proposal_id: UUID
) -> Any:
    """The proposal row; a proposal of the caller that the table lacks is registered first."""
    row = await apply.find(session, proposal_id)
    factory = _factory(request)
    if row is None and factory is not None:
        scan = await _scan(factory, context, session)
        await apply.register(session, _who(context), scan.proposals)
        row = await apply.find(session, proposal_id)
    return row


async def _capped(request: Request, context: TenantContext) -> bool:
    """True when the monthly cap blocks a model call; the GET retry resumes the graph later."""
    try:
        await request.app.state.cap_guard.ensure_under_cap(context)
    except CapReachedError:
        return True
    return False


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
    # The task runs after the request transaction commits: no row lock is held during the model.
    plan = Plan(row.session_id, row.dashboard_id, True)
    task = (
        None
        if await _capped(request, context)
        else BackgroundTask(_resume_all, factory, context, [plan])
    )
    return JSONResponse(widget, background=task)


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
    plan = Plan(row.session_id, row.dashboard_id, False)
    task = (
        None
        if await _capped(request, context)
        else BackgroundTask(_resume_all, factory, context, [plan])
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT, background=task)
