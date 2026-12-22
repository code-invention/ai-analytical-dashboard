"""The `agent.resume` job: resume the paused agent turn of one decided proposal (AIAD-309).

The handler acts as the proposing user (role aiad_app, RLS) and not as the worker. The decision
comes only from `app.widget_proposal`, the roles only from `app.user_account`, never from the
payload. The handler writes no widget, no proposal and no decision audit row (REQ-067); its only
writes are the checkpoints and the audit rows of the turn. ADR-006 and ADR-003, Amendment
2026-12-04.
"""

import asyncio
from collections.abc import Sequence
from typing import Any
from uuid import UUID

import structlog
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.agent.checkpointer import thread_id
from aiad.agent.compose import build_turn_factory
from aiad.agent.graph import turn_config
from aiad.agent.guard import CapGuard, CapReachedError
from aiad.agent.thread_lock import thread_lock
from aiad.agent.tools.propose_changes import TOOL_NAME
from aiad.agent.tools.propose_changes import proposal_id as derive_id
from aiad.api.chat import TurnFactory
from aiad.auth.roles import INACTIVE_ROLES, Role
from aiad.config import Settings
from aiad.dashboards import apply
from aiad.dashboards.changeset import ChangeSet
from aiad.sync.queue import Job, Lane
from aiad.sync.worker import Handler
from aiad.tenancy.context import TenantContext, tenant_session

KIND = "agent.resume"
LANE: Lane = "low"
# A chat turn holds the thread lock past its answer deadline (proposals, SSE drain).
LOCK_MARGIN_SECONDS = 15

logger = structlog.get_logger()


def dedupe_key(proposal_id: UUID) -> str:
    """One open job per proposal."""
    return f"{KIND}:{proposal_id}"


def resume_payload(proposal_id: UUID, user_id: str) -> dict[str, str]:
    return {"proposal_id": str(proposal_id), "user_id": str(user_id)}


class ResumeTimeoutError(Exception):
    """The resumed turn passed the answer timeout; the job retries."""


class _Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: UUID
    user_id: UUID


async def _roles(engine: AsyncEngine, tenant_id: str, user_id: str) -> tuple[str, ...] | None:
    async with tenant_session(engine, TenantContext(tenant_id, user_id, ())) as session:
        row = (
            await session.execute(
                text("SELECT roles FROM app.user_account WHERE user_id = :u"), {"u": user_id}
            )
        ).one_or_none()
    return None if row is None else tuple(row[0])


async def _proposal(engine: AsyncEngine, context: TenantContext, proposal_id: UUID) -> Any:
    async with tenant_session(engine, context) as session:
        return await apply.find(session, proposal_id)


def _proposal_call_ids(
    messages: Sequence[AnyMessage], proposal_id: UUID, changes: ChangeSet
) -> set[str]:
    """IDs of the propose_changes calls whose proposal ID derives to this proposal."""
    return {
        str(c["id"])
        for m in messages
        if isinstance(m, AIMessage)
        for c in m.tool_calls
        if c["name"] == TOOL_NAME and derive_id(str(c["id"]), changes) == proposal_id
    }


def _safe_to_continue(state: Any, proposal_id: UUID, changes: ChangeSet) -> bool:
    """Retry after a failed model call: the result of this proposal is in the thread, nothing
    followed it, and no interrupt is pending (ADR-006, Amendment 2026-12-04)."""
    if state.interrupts or not state.next:
        return False
    messages: list[AnyMessage] = list(state.values.get("messages", []))
    calls = _proposal_call_ids(messages, proposal_id, changes)
    at = next(
        (
            i
            for i, m in enumerate(messages)
            if isinstance(m, ToolMessage) and m.tool_call_id in calls
        ),
        None,
    )
    if at is None:
        return False
    return not any(isinstance(m, AIMessage | HumanMessage) for m in messages[at + 1 :])


def make_resume_handler(
    app_engine: AsyncEngine,
    settings: Settings,
    *,
    turn_factory: TurnFactory | None = None,
    cap_guard: CapGuard | None = None,
) -> Handler:
    factory = turn_factory or build_turn_factory(
        settings, app_engine, cap_guard=cap_guard or CapGuard(app_engine)
    )
    if factory is None:
        raise ValueError("AI_PROVIDER must be set to resume agent turns")
    timeout = settings.ai_answer_timeout_seconds
    lock_wait = timeout + LOCK_MARGIN_SECONDS

    async def handle(_session: AsyncSession, job: Job) -> None:
        # The aiad_worker session is unused: all data work runs as aiad_app.
        log = logger.bind(tenant_id=job.tenant_id, attempt=job.attempts)

        def skip(reason: str) -> None:
            log.info("agent_resume_skipped", reason=reason)

        try:
            payload = _Payload.model_validate(job.payload)
        except ValidationError:
            return skip("bad_payload")
        user = str(payload.user_id)
        log = log.bind(proposal_id=str(payload.proposal_id))

        roles = await _roles(app_engine, job.tenant_id, user)
        if roles is None or Role.MANAGEMENT not in roles:
            return skip("not_management")
        context = TenantContext(
            job.tenant_id, user, tuple(r for r in roles if r not in INACTIVE_ROLES)
        )
        row = await _proposal(app_engine, context, payload.proposal_id)
        if row is None:
            return skip("no_proposal")
        if str(row.user_id) != user:
            return skip("user_mismatch")
        if row.status == "pending":
            return skip("undecided")
        if row.changes is None:
            return skip("old_kind")  # a one-widget proposal of before; its tool is gone
        changes = ChangeSet.model_validate(row.changes)
        approved = row.status == "approved"

        thread = thread_id(job.tenant_id, user, str(row.session_id))
        async with (
            thread_lock(app_engine, thread, wait_seconds=lock_wait),
            factory(context, dashboard_id=row.dashboard_id, cap_each_model_call=True) as turn,
        ):
            state = await turn.graph.aget_state({"configurable": {"thread_id": thread}})
            pending = next(
                (
                    i
                    for i in state.interrupts
                    if isinstance(i.value, dict)
                    and i.value.get("proposal", {}).get("id") == str(payload.proposal_id)
                ),
                None,
            )
            command: Command[Any] | None
            if pending is not None:
                command = Command(resume={pending.id: {"approved": approved}})
            elif _safe_to_continue(state, payload.proposal_id, changes):
                command = None
            else:
                return skip("nothing_to_resume")
            deadline = asyncio.timeout(timeout)  # made first: the except path reads it
            try:
                async with turn_config(thread, turn.callbacks) as config, deadline:
                    await turn.graph.ainvoke(command, config)
            except CapReachedError:
                log.info("agent_resume_capped")
                return
            except TimeoutError as error:
                if not deadline.expired():
                    raise
                log.error("agent_resume_timeout")
                raise ResumeTimeoutError from error
        log.info("agent_resume_done")

    return handle
