"""Versioned metric definitions with Management approval (AIAD-142, REQ-020, REQ-019).

A definition is one row per (tenant, key, version). An Admin adds a draft version; a
Management user approves it. The approved version in use is the highest approved one, so a new
draft never replaces it before approval. Row-level security enforces who may write.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

# The nine metrics of PRD 4.3 and REQ-019. Migration 0016 seeds one draft per key and tenant.
METRIC_KEYS = (
    "utilization",
    "billable_ratio",
    "budget_burn",
    "revenue",
    "revenue_forecast",
    "project_margin",
    "unbilled_hours",
    "pipeline",
    "delivery_health",
)
MAX_TEXT = 4000

DRAFT = "draft"
APPROVED = "approved"

_VERSIONS = text(
    "SELECT key, version, text, status, created_by, created_at, approver, approved_at"
    " FROM app.metric_definition"
    " WHERE tenant_id = :tenant_id AND (CAST(:key AS text) IS NULL OR key = :key)"
    " ORDER BY key, version DESC"
)
_INSERT = text(
    "INSERT INTO app.metric_definition (tenant_id, key, version, text, status, created_by)"
    " SELECT :tenant_id, :key, coalesce(max(version), 0) + 1, :text, 'draft', :user_id"
    " FROM app.metric_definition WHERE tenant_id = :tenant_id AND key = :key"
    " RETURNING key, version, text, status, created_by, created_at, approver, approved_at"
)
_APPROVE = text(
    "UPDATE app.metric_definition SET status = 'approved', approver = :user_id,"
    " approved_at = now() WHERE tenant_id = :tenant_id AND key = :key AND version = :version"
    " AND status = 'draft' AND NOT EXISTS (SELECT 1 FROM app.metric_definition o"
    " WHERE o.tenant_id = :tenant_id AND o.key = :key AND o.status = 'approved'"
    " AND o.version > :version)"
    " RETURNING key, version, text, status, created_by, created_at, approver, approved_at"
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@dataclass(frozen=True)
class Version:
    key: str
    version: int
    text: str
    status: str
    created_by: str
    created_at: datetime
    approver: str | None
    approved_at: datetime | None

    def to_json(self) -> dict[str, object]:
        return {
            "key": self.key,
            "version": self.version,
            "definitionText": self.text,
            "status": self.status,
            "createdBy": self.created_by,
            "createdAt": self.created_at.isoformat(),
            "approvedBy": self.approver,
            "approvedAt": _iso(self.approved_at),
        }


class SelfApprovalError(Exception):
    """The approver created the version (four-eyes rule)."""


class ConflictError(Exception):
    """The change cannot apply to the current state of the definition."""


def _version(row: Row[Any]) -> Version:
    return Version(**row._mapping)


def current_approved(versions: list[Version]) -> Version | None:
    """The version in use: the highest approved one (versions are in any order)."""
    approved = [v for v in versions if v.status == APPROVED]
    return max(approved, key=lambda v: v.version, default=None)


def summarize(key: str, versions: list[Version]) -> dict[str, object]:
    """One metric for the list and detail views; `definition_status` drives the draft label.

    A key with no stored version (a tenant added after migration 0016) is a draft with no text.
    """
    if not versions:
        return {
            "key": key,
            "definition_status": DRAFT,
            "version": None,
            "definitionText": None,
            "approvedBy": None,
            "approvedAt": None,
            "latestVersion": None,
            "pendingDraft": False,
        }
    in_use = current_approved(versions)
    latest = max(versions, key=lambda v: v.version)
    shown = in_use or latest
    return {
        "key": key,
        "definition_status": APPROVED if in_use else DRAFT,
        "version": shown.version,
        "definitionText": shown.text,
        "approvedBy": shown.approver,
        "approvedAt": _iso(shown.approved_at),
        "latestVersion": latest.version,
        "pendingDraft": latest.status == DRAFT and in_use is not None,
    }


async def list_versions(session: AsyncSession, tenant_id: str, key: str | None) -> list[Version]:
    rows = (await session.execute(_VERSIONS, {"tenant_id": tenant_id, "key": key})).all()
    return [_version(r) for r in rows]


async def add_draft(
    session: AsyncSession, tenant_id: str, user_id: str, key: str, definition: str
) -> Version:
    try:
        async with session.begin_nested():
            row = (
                await session.execute(
                    _INSERT,
                    {"tenant_id": tenant_id, "key": key, "text": definition, "user_id": user_id},
                )
            ).one()
    except IntegrityError:
        # Two drafts raced for the same version number; the caller can retry.
        raise ConflictError("Another draft was saved at the same time. Retry.") from None
    return _version(row)


async def approve(
    session: AsyncSession, tenant_id: str, user_id: str, key: str, version: int
) -> Version | None:
    """Approve a draft; None if the version does not exist.

    Raises SelfApprovalError for the creator and ConflictError for a state conflict.
    """
    versions = await list_versions(session, tenant_id, key)
    target = next((v for v in versions if v.version == version), None)
    if target is None:
        return None
    if target.status != DRAFT:
        raise ConflictError("The version is already approved.")
    if target.created_by == user_id:
        raise SelfApprovalError("You cannot approve a version you created.")
    in_use = current_approved(versions)
    if in_use is not None and in_use.version > version:
        raise ConflictError("A newer version is already approved.")
    row = (
        await session.execute(
            _APPROVE,
            {"tenant_id": tenant_id, "user_id": user_id, "key": key, "version": version},
        )
    ).first()
    if row is None:
        raise ConflictError("The version changed meanwhile: it is approved or a newer one is.")
    return _version(row)
