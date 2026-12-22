"""A pending proposal as the agent checkpoint holds it, and as the API sends it (REQ-042).

No database access here: the chat stream and the approvals API both read the interrupt value of
`propose_changes` through `parse`.
"""

import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from aiad.dashboards.changeset import ChangeSet, changes_hash

_HASH = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Pending:
    """A proposal read from the agent checkpoint of the signed-in user."""

    id: UUID
    session_id: UUID
    changes: ChangeSet
    base: str
    digest: str
    dashboard_title: str
    current: dict[str, Any]  # the specs that the steps replace, remove or move


def parse(session_id: UUID, user_id: str, value: Any) -> Pending | None:
    """One interrupt value to a proposal; anything malformed or foreign is skipped."""
    proposal = value.get("proposal") if isinstance(value, dict) else None
    if not isinstance(proposal, dict) or proposal.get("user_id") != user_id:
        return None
    try:
        proposal_id = UUID(str(proposal.get("id")))
        changes = ChangeSet.model_validate(proposal.get("changes"))
    except (ValueError, ValidationError):
        return None
    base, digest = proposal.get("base"), proposal.get("hash")
    if not isinstance(base, str) or not _HASH.fullmatch(base):
        return None
    if not isinstance(digest, str) or digest != changes_hash(changes, base):
        return None
    title, current = proposal.get("dashboard_title"), proposal.get("current")
    return Pending(
        proposal_id,
        session_id,
        changes,
        base,
        digest,
        title if isinstance(title, str) else "",
        current if isinstance(current, dict) else {},
    )


def _shape(
    proposal_id: UUID,
    session_id: UUID,
    changes: ChangeSet,
    *,
    status: str,
    digest: str | None,
    dashboard_id: UUID | None,
    title: str,
    current: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": str(proposal_id),
        "sessionId": str(session_id),
        "status": status,
        "hash": digest,
        "dashboardId": str(dashboard_id) if dashboard_id else None,
        "dashboardTitle": title,
        "isNewDashboard": changes.dashboard_id is None,
        "steps": [step.model_dump(mode="json") for step in changes.steps],
        "current": current,
    }


def payload(item: Pending) -> dict[str, Any]:
    """A pending proposal as the API and the chat stream send it (no user ID)."""
    return _shape(
        item.id,
        item.session_id,
        item.changes,
        status="pending",
        digest=item.digest,
        dashboard_id=item.changes.dashboard_id,
        title=item.dashboard_title,
        current=item.current,
    )


def closed_payload(
    proposal_id: UUID,
    session_id: UUID,
    changes: ChangeSet,
    *,
    status: str,
    dashboard_id: UUID | None,
    title: str,
) -> dict[str, Any]:
    """A proposal that is approved, rejected or ended, for the chat history. It has no hash,
    so nobody can decide it again."""
    return _shape(
        proposal_id,
        session_id,
        changes,
        status=status,
        digest=None,
        dashboard_id=dashboard_id,
        title=title,
        current={},
    )
