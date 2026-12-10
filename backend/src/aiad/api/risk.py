"""Projects at risk and their thresholds (AIAD-227, REQ-032; Jira rules only).

Management of the active tenant only (the guard sits in main.py). The routes read the view
curated.v_project_risk and the table app.risk_threshold; migration 0057 defines the rules.
The budget burn and margin rules are deferred (REQ-019, MOCO scope): they give no flag here.
"""

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from aiad.admin.audit import record_admin_change
from aiad.auth.guards import ManagementContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(tags=["risk"])

DEFAULT_OVERDUE_PERCENT = Decimal(20)
DEFAULT_COMPLETION_PERCENT = Decimal(70)

_AT_RISK = text(
    "SELECT project_id, project_name, overdue_flag, overdue_percent, overdue_issues,"
    " open_issues, overdue_threshold_percent, sprint_completion_flag,"
    " sprint_completion_percent, sprint_resolved, sprint_issues,"
    " sprint_completion_threshold_percent"
    " FROM curated.v_project_risk WHERE overdue_flag OR sprint_completion_flag"
    " ORDER BY project_name, project_id"
)
_READ_SQL = (
    "SELECT overdue_share_percent, sprint_completion_percent FROM app.risk_threshold"
    " WHERE tenant_id = :tenant_id"
)
_READ = text(_READ_SQL)
_READ_LOCKED = text(_READ_SQL + " FOR UPDATE")
_UPSERT = text(
    "INSERT INTO app.risk_threshold (tenant_id, overdue_share_percent, sprint_completion_percent)"
    " VALUES (:tenant_id, :overdue, :completion)"
    " ON CONFLICT (tenant_id) DO UPDATE SET overdue_share_percent = :overdue,"
    " sprint_completion_percent = :completion, updated_at = now()"
    " RETURNING overdue_share_percent, sprint_completion_percent"
)

Percent = Annotated[Decimal, Field(ge=1, le=100, decimal_places=2, allow_inf_nan=False)]


class ThresholdsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overdueSharePercent: Percent  # noqa: N815
    sprintCompletionPercent: Percent  # noqa: N815


def _pct(value: Decimal) -> float:
    return float(value)


def _text(value: Decimal) -> str:
    return f"{float(value):g}"


def _rules(row: Any) -> list[dict[str, object]]:
    rules: list[dict[str, object]] = []
    if row.overdue_flag:
        rules.append(
            {
                "rule": "overdue_issues",
                "text": (
                    f"More than {_text(row.overdue_threshold_percent)}% of the open issues are"
                    f" overdue ({_text(row.overdue_percent)}%: {row.overdue_issues} of"
                    f" {row.open_issues})."
                ),
                "measuredPercent": _pct(row.overdue_percent),
                "thresholdPercent": _pct(row.overdue_threshold_percent),
            }
        )
    if row.sprint_completion_flag:
        rules.append(
            {
                "rule": "sprint_completion",
                "text": (
                    "The last closed sprint completed less than"
                    f" {_text(row.sprint_completion_threshold_percent)}% of its issues"
                    f" ({_text(row.sprint_completion_percent)}%: {row.sprint_resolved} of"
                    f" {row.sprint_issues})."
                ),
                "measuredPercent": _pct(row.sprint_completion_percent),
                "thresholdPercent": _pct(row.sprint_completion_threshold_percent),
            }
        )
    return rules


@router.get("/api/projects/at-risk")
async def list_projects_at_risk(session: TenantSession) -> dict[str, object]:
    rows = (await session.execute(_AT_RISK)).all()
    return {
        "projects": [
            {"projectId": str(r.project_id), "projectName": r.project_name, "rules": _rules(r)}
            for r in rows
        ]
    }


def _values(overdue: Decimal, completion: Decimal) -> dict[str, float]:
    return {"overdueSharePercent": _pct(overdue), "sprintCompletionPercent": _pct(completion)}


@router.get("/api/settings/risk-thresholds")
async def get_thresholds(session: TenantSession, context: ManagementContext) -> dict[str, float]:
    row = (await session.execute(_READ, {"tenant_id": context.tenant_id})).first()
    if row is None:
        return _values(DEFAULT_OVERDUE_PERCENT, DEFAULT_COMPLETION_PERCENT)
    return _values(row.overdue_share_percent, row.sprint_completion_percent)


@router.put("/api/settings/risk-thresholds")
async def put_thresholds(
    body: ThresholdsBody, session: TenantSession, context: ManagementContext
) -> dict[str, float]:
    old = (await session.execute(_READ_LOCKED, {"tenant_id": context.tenant_id})).first()
    old_overdue = DEFAULT_OVERDUE_PERCENT if old is None else old.overdue_share_percent
    old_completion = DEFAULT_COMPLETION_PERCENT if old is None else old.sprint_completion_percent
    new = (
        await session.execute(
            _UPSERT,
            {
                "tenant_id": context.tenant_id,
                "overdue": body.overdueSharePercent,
                "completion": body.sprintCompletionPercent,
            },
        )
    ).one()
    # Numbers only: no project name or record value goes into the audit row.
    await record_admin_change(
        session,
        context,
        "settings.risk_thresholds_changed",
        "risk-thresholds",
        detail=(
            f"overdueSharePercent {_text(old_overdue)} -> {_text(new.overdue_share_percent)};"
            f" sprintCompletionPercent {_text(old_completion)}"
            f" -> {_text(new.sprint_completion_percent)}"
        ),
    )
    return _values(new.overdue_share_percent, new.sprint_completion_percent)
