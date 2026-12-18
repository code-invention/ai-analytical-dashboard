"""Proposals: store, list, preview and decide them; apply an approved change set (REQ-043).

The agent only proposes (it has no write path). The API writes as aiad_app, and only when the
signed-in user is the proposing user, the approval carries the stored hash, and the dashboard is
still in the state of the preview. Apply writes every step or nothing. Approve and reject each
write one audit row in the same transaction as the decision.

The SQL of a widget on an AI query passes the SQL checks again at Apply, then goes into the widget
row. It never comes from the request: only from the stored change set.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent import resume
from aiad.agent.sql_guard import SqlRejectedError
from aiad.audit.writer import safe_request_id
from aiad.dashboards import ai_query, service
from aiad.dashboards.changeset import (
    ChangeSet,
    Current,
    Plan,
    UnknownWidgetError,
    changes_hash,
    plan,
    state_hash,
)
from aiad.dashboards.proposal import Pending, payload
from aiad.dashboards.service import Caller, LayoutItem
from aiad.dashboards.spec import WidgetSpec
from aiad.logging import get_request_id
from aiad.sync.queue import enqueue

OLD_KIND = "This proposal can no longer be decided. Ask the AI for a new proposal."
STALE = "The dashboard changed after the preview. Ask the AI for a new preview."
BAD_SQL = "An AI query of this proposal is not allowed. Ask the AI for a new proposal."


class NotYourProposalError(Exception):
    """The proposal belongs to another user; nothing was written."""


class ProposalStateError(Exception):
    """The proposal cannot be decided now (already decided, or it no longer fits the preview)."""


_COLUMNS = (
    "id, session_id, user_id, dashboard_id, changes, base_hash, spec_hash, status"
    " FROM app.widget_proposal"
)


async def register(session: AsyncSession, who: Caller, item: Pending) -> None:
    """Store one checkpoint proposal; nothing is stored for a dashboard the caller cannot see."""
    await session.execute(
        text(
            "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id,"
            " dashboard_id, changes, base_hash, spec_hash)"
            " SELECT :id, :t, :u, :s, CAST(:d AS uuid), CAST(:changes AS jsonb), :base, :h"
            " WHERE CAST(:d AS uuid) IS NULL OR EXISTS (SELECT 1 FROM app.dashboard d"
            " WHERE d.id = CAST(:d AS uuid) AND d.tenant_id = :t)"
            " ON CONFLICT (id) DO NOTHING"
        ),
        {
            "id": item.id,
            "t": who.tenant_id,
            "u": who.user_id,
            "s": item.session_id,
            "d": item.changes.dashboard_id,
            "changes": item.changes.model_dump_json(),
            "base": item.base,
            "h": item.digest,
        },
    )


async def find(session: AsyncSession, proposal_id: UUID) -> Any:
    """The row of any user of the tenant, or None."""
    result = await session.execute(
        text(f"SELECT {_COLUMNS} WHERE id = :id"),  # noqa: S608
        {"id": proposal_id},
    )
    return result.one_or_none()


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
    # write right hides the proposal. A proposal for a new dashboard needs neither.
    targets = [c.changes.dashboard_id for c in candidates if c.changes.dashboard_id]
    owned = await session.execute(
        text("SELECT id FROM app.dashboard WHERE id = ANY(:ids) AND owner_id::text = :u"),
        {"ids": targets, "u": who.user_id},
    )
    mine = {row.id for row in owned}
    return [
        payload(c)
        for c in candidates
        if c.id not in done and (c.changes.dashboard_id is None or c.changes.dashboard_id in mine)
    ]


async def _planned(session: AsyncSession, who: Caller, changes: ChangeSet, base: str) -> Plan:
    """The plan on the dashboard as it is now; refused when it is not the state of the preview."""
    rows: list[Any] = []
    if changes.dashboard_id is not None:
        _, rows = await service.own_widgets(session, who, changes.dashboard_id)
    current = [Current(row.id, row.spec, row.x, row.y, row.ai_sql) for row in rows]
    if state_hash(current) != base:
        raise ProposalStateError(STALE)
    try:
        return plan(current, changes)
    except UnknownWidgetError as error:
        raise ProposalStateError(STALE) from error


async def preview(session: AsyncSession, who: Caller, item: Pending) -> dict[str, Any]:
    """The dashboard after the change set, with a mark per widget. Reads only (REQ-042)."""
    result = await _planned(session, who, item.changes, item.base)
    return {
        **payload(item),
        "widgets": [
            {
                "id": str(w.id) if w.id else None,
                "spec": w.spec,
                "sources": service._sources(w.spec),  # noqa: SLF001
                "x": w.x,
                "y": w.y,
                "mark": w.mark,
                # A widget on an AI query: its SQL, and the step that gives it (null when the
                # dashboard has it already). The preview reads the rows by that reference.
                "sql": w.sql,
                "step": w.step,
            }
            for w in result.widgets
        ],
        "removed": [{"id": str(w.id), "spec": w.spec} for w in result.removed],
    }


async def _audit(
    session: AsyncSession, who: Caller, row: Any, decision: str, dashboard_id: UUID | None = None
) -> None:
    await session.execute(
        text(
            "INSERT INTO app.audit_event (tenant_id, user_id, request_id, step_type, tool_name,"
            " input_summary, status) VALUES (:t, :u, :request_id, 'approval', 'propose_changes',"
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
                    f"hash {row.spec_hash}",
                    f"dashboard {dashboard_id}" if dashboard_id else "",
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


async def _write(session: AsyncSession, who: Caller, row: Any, changes: ChangeSet) -> UUID:
    """Write every step of the change set; the caller's savepoint undoes all of it on a refusal."""
    if changes.dashboard_id is not None:
        # Hold the dashboard before the check against the preview: no other write lands
        # between that check and the last step.
        await service.hold(session, who, changes.dashboard_id)
    result = await _planned(session, who, changes, row.base_hash)
    for step in changes.steps:
        if (sql := getattr(step, "sql", None)) is not None:
            try:
                ai_query.check(sql)
            except SqlRejectedError as error:
                raise ProposalStateError(BAD_SQL) from error
    dashboard_id = changes.dashboard_id
    if dashboard_id is None:
        created = await service.create(session, who, changes.new_title or "")
        dashboard_id = UUID(created["id"])
        await session.execute(
            text("UPDATE app.widget_proposal SET dashboard_id = :d WHERE id = :id"),
            {"d": dashboard_id, "id": row.id},
        )
    for gone in result.removed:
        await service.delete_widget(session, who, gone.id)
    layout: list[LayoutItem] = []
    for w in result.widgets:
        if w.mark == "unchanged":
            continue
        spec = WidgetSpec.model_validate(w.spec)
        widget_id = w.id
        if widget_id is None:
            added = await service.add_widget(session, who, dashboard_id, spec, "ai_approved", w.sql)
            widget_id = UUID(added["id"])
        elif w.mark == "changed":
            await service.replace_widget(session, who, widget_id, spec, "ai_approved", w.sql)
        layout.append(LayoutItem(widget_id, w.x, w.y, spec.layout.w, spec.layout.h))
    if layout:
        await service.save_layout(session, who, dashboard_id, layout)
    return dashboard_id


async def approve(
    session: AsyncSession, who: Caller, row: Any, approved_hash: str
) -> dict[str, Any]:
    """Apply a pending proposal after its user approved the same hash; returns the dashboard."""
    _pending_own(who, row)
    if row.changes is None:
        raise ProposalStateError(OLD_KIND)
    changes = ChangeSet.model_validate(row.changes)
    # Both compares: the client saw this hash, and the stored change set still produces it.
    if approved_hash != row.spec_hash or changes_hash(changes, row.base_hash) != row.spec_hash:
        raise ProposalStateError("The proposal changed after the preview; approve the new preview.")
    # A savepoint: a refusal after the claim undoes the claim, and the caller still commits.
    async with session.begin_nested():
        await _claim(session, who, row, "approved")
        dashboard_id = await _write(session, who, row, changes)
        await _audit(session, who, row, "approved", dashboard_id)
        await _enqueue_resume(session, who, row)
    return await service.get(session, who, dashboard_id)


async def reject(session: AsyncSession, who: Caller, row: Any) -> None:
    _pending_own(who, row)
    async with session.begin_nested():
        await _claim(session, who, row, "rejected")
        await _audit(session, who, row, "rejected")
        await _enqueue_resume(session, who, row)
