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

from aiad.agent.tools.propose_widget import spec_hash
from aiad.audit.writer import safe_request_id
from aiad.dashboards import service
from aiad.dashboards.service import Caller, NotFoundError
from aiad.dashboards.spec import WidgetSpec
from aiad.logging import get_request_id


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


async def register(session: AsyncSession, who: Caller, pending: list[Pending]) -> None:
    """Store checkpoint proposals that the table does not hold yet."""
    for item in pending:
        await session.execute(
            text(
                "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id,"
                " dashboard_id, target_widget_id, spec, spec_hash)"
                " VALUES (:id, :t, :u, :s, :d, :w, CAST(:spec AS jsonb), :h)"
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


async def list_pending(session: AsyncSession, who: Caller) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            text(
                f"SELECT {_COLUMNS} WHERE user_id::text = :u AND status = 'pending'"  # noqa: S608
                " ORDER BY created_at, id"
            ),
            {"u": who.user_id},
        )
    ).all()
    current = await _current_specs(
        session, [r.target_widget_id for r in rows if r.target_widget_id]
    )
    return [
        {
            "id": str(r.id),
            "sessionId": str(r.session_id),
            "current": current.get(r.target_widget_id) if r.target_widget_id else None,
            "proposed": r.spec,
            "specHash": r.spec_hash,
            "status": r.status,
        }
        for r in rows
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
