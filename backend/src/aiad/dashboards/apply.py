"""Widget proposals: store, list and decide them; apply an approved widget (AIAD-176, REQ-043).

The agent only proposes (it has no write path). The API writes the widget as aiad_app, and only
when the signed-in user is the proposing user and the approval carries the stored spec hash.
Approve and reject each write one audit row in the same transaction as the decision.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent import resume
from aiad.agent.tools.propose_widget import spec_hash
from aiad.audit.writer import safe_request_id
from aiad.dashboards import service
from aiad.dashboards.service import Caller, NotFoundError
from aiad.dashboards.spec import WidgetSpec
from aiad.logging import get_request_id
from aiad.sync.queue import enqueue


class NotYourProposalError(Exception):
    """The proposal belongs to another user; nothing was written."""


class ProposalStateError(Exception):
    """The proposal cannot be decided now (already decided or the spec hash does not match)."""


@dataclass(frozen=True)
class Pending:
    """A proposal read from the agent checkpoint of the signed-in user."""

    id: UUID
    session_id: UUID
    dashboard_id: UUID
    target_widget_id: UUID | None
    spec: WidgetSpec
    spec_hash: str


_COLUMNS = (
    "id, session_id, user_id, dashboard_id, target_widget_id, spec, spec_hash, status"
    " FROM app.widget_proposal"
)


async def register(session: AsyncSession, who: Caller, item: Pending) -> None:
    """Store one checkpoint proposal; nothing is stored for a dashboard the caller cannot see."""
    await session.execute(
        text(
            "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id,"
            " dashboard_id, target_widget_id, spec, spec_hash)"
            " SELECT :id, d.tenant_id, :u, :s, d.id, :w, CAST(:spec AS jsonb), :h"
            " FROM app.dashboard d WHERE d.id = :d AND d.tenant_id = :t"
            " ON CONFLICT (id) DO NOTHING"
        ),
        {
            "id": item.id,
            "t": who.tenant_id,
            "u": who.user_id,
            "s": item.session_id,
            "d": item.dashboard_id,
            "w": item.target_widget_id,
            "spec": item.spec.model_dump_json(),
            "h": item.spec_hash,
        },
    )


async def find(session: AsyncSession, proposal_id: UUID) -> Any:
    """The row of any user of the tenant, or None."""
    result = await session.execute(
        text(f"SELECT {_COLUMNS} WHERE id = :id"),  # noqa: S608
        {"id": proposal_id},
    )
    return result.one_or_none()


async def _current_specs(session: AsyncSession, ids: list[UUID]) -> dict[UUID, Any]:
    if not ids:
        return {}
    rows = await session.execute(
        text("SELECT id, spec FROM app.widget WHERE id = ANY(:ids)"), {"ids": ids}
    )
    return {row.id: row.spec for row in rows}


async def list_pending(
    session: AsyncSession, who: Caller, candidates: list[Pending]
) -> list[dict[str, Any]]:
    """The checkpoint proposals that nobody decided yet. Reads only: nothing is stored."""
    if not candidates:
        return []
    decided = await session.execute(
        text("SELECT id FROM app.widget_proposal WHERE id = ANY(:ids) AND status <> 'pending'"),
        {"ids": [c.id for c in candidates]},
    )
    done = {row.id for row in decided}
    # Only dashboards that still exist and that the caller owns: a deleted dashboard or a lost
    # write right hides the proposal.
    owned = await session.execute(
        text("SELECT id FROM app.dashboard WHERE id = ANY(:ids) AND owner_id::text = :u"),
        {"ids": [c.dashboard_id for c in candidates], "u": who.user_id},
    )
    mine = {row.id for row in owned}
    open_items = [c for c in candidates if c.id not in done and c.dashboard_id in mine]
    current = await _current_specs(
        session, [c.target_widget_id for c in open_items if c.target_widget_id]
    )
    return [
        {
            "id": str(c.id),
            "sessionId": str(c.session_id),
            "dashboardId": str(c.dashboard_id),
            "targetWidgetId": str(c.target_widget_id) if c.target_widget_id else None,
            "current": current.get(c.target_widget_id) if c.target_widget_id else None,
            "proposed": c.spec.model_dump(mode="json"),
            "specHash": c.spec_hash,
            "status": "pending",
        }
        for c in open_items
    ]


async def _audit(
    session: AsyncSession, who: Caller, row: Any, decision: str, widget_id: str | None = None
) -> None:
    await session.execute(
        text(
            "INSERT INTO app.audit_event (tenant_id, user_id, request_id, step_type, tool_name,"
            " input_summary, status) VALUES (:t, :u, :request_id, 'approval', 'propose_widget',"
            " :summary, 'ok')"
        ),
        {
            "t": who.tenant_id,
            "u": who.user_id,
            "request_id": safe_request_id(get_request_id()),
            "summary": " ".join(
                part
                for part in (
                    f"proposal {row.id} {decision}",
                    f"spec {row.spec_hash}",
                    f"widget {widget_id}" if widget_id else "",
                )
                if part
            ),
        },
    )


async def _claim(session: AsyncSession, who: Caller, row: Any, status: str) -> None:
    """Take the pending proposal before any write; a concurrent decision gets no row."""
    result = await session.execute(
        text(
            "UPDATE app.widget_proposal SET status = :status, approver_id = :u,"
            " decided_at = now() WHERE id = :id AND status = 'pending' RETURNING id"
        ),
        {"status": status, "u": who.user_id, "id": row.id},
    )
    if result.one_or_none() is None:
        raise ProposalStateError("The proposal was already decided.")


async def _enqueue_resume(session: AsyncSession, who: Caller, row: Any) -> None:
    """One agent.resume job per decided proposal, in the decision transaction (AIAD-312)."""
    await enqueue(
        session,
        who.tenant_id,
        resume.KIND,
        resume.LANE,
        payload=resume.resume_payload(row.id, who.user_id),
        dedupe_key=resume.dedupe_key(row.id),
    )


def _pending_own(who: Caller, row: Any) -> None:
    if str(row.user_id) != who.user_id:
        raise NotYourProposalError
    if row.status != "pending":
        raise ProposalStateError("The proposal was already decided.")


async def approve(
    session: AsyncSession, who: Caller, row: Any, approved_hash: str, dashboard_id: UUID | None
) -> dict[str, Any]:
    """Apply the widget of a pending proposal after the same user approved the same spec."""
    _pending_own(who, row)
    spec = WidgetSpec.model_validate(row.spec)
    # Both compares: the client saw this hash, and the stored spec still produces it.
    if approved_hash != row.spec_hash or spec_hash(spec) != row.spec_hash:
        raise ProposalStateError("The spec changed after the preview; approve the new preview.")
    if dashboard_id is not None and dashboard_id != row.dashboard_id:
        raise ProposalStateError("The proposal belongs to another dashboard.")
    # A savepoint: a refusal after the claim undoes the claim, and the caller still commits.
    async with session.begin_nested():
        await _claim(session, who, row, "approved")
        if row.target_widget_id is None:
            widget = await service.add_widget(session, who, row.dashboard_id, spec, "ai_approved")
        else:
            widget = await _replace(session, who, row, spec)
        await _audit(session, who, row, "approved", widget["id"])
        await _enqueue_resume(session, who, row)
    return widget


async def _replace(
    session: AsyncSession, who: Caller, row: Any, spec: WidgetSpec
) -> dict[str, Any]:
    on_dashboard = await session.execute(
        text("SELECT 1 FROM app.widget WHERE id = :w AND dashboard_id = :d"),
        {"w": row.target_widget_id, "d": row.dashboard_id},
    )
    if on_dashboard.one_or_none() is None:
        raise NotFoundError
    return await service.replace_widget(session, who, row.target_widget_id, spec, "ai_approved")


async def reject(session: AsyncSession, who: Caller, row: Any) -> None:
    _pending_own(who, row)
    async with session.begin_nested():
        await _claim(session, who, row, "rejected")
        await _audit(session, who, row, "rejected")
        await _enqueue_resume(session, who, row)
