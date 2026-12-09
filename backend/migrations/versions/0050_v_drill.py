"""Curated record views v_drill_time_entry, v_drill_issue and v_drill_deal, for the drill-down.

REQ-028 (AIAD-194, ADR-012). Each view lists the records behind one widget value and only the
columns that the drill-down API returns or filters on. The views run as aiad_curated_owner, so
RLS of the core tables applies to that owner: Management of the session tenant only. As for
the Client 360 views of migration 0032, aiad_app and aiad_ai get SELECT only.
The record sets follow the aggregates: a time entry is one row of the hours aggregate, an open
issue is one of the open issues of the delivery health view, a deal is one of the pipeline.

Revision ID: 0050
Revises: 0049
"""

from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None

_VIEWS = {
    # team_ids is an array, so a person in two teams does not double a record.
    "v_drill_time_entry": """
SELECT te.tenant_id, te.id AS entry_id, te.entry_date,
       date_trunc('month', te.entry_date)::date AS period_month, te.hours, te.billable,
       te.person_id, te.project_id, p.client_id,
       coalesce((SELECT array_agg(tm.team_id) FROM core.team_member tm
                 WHERE tm.tenant_id = te.tenant_id AND tm.person_id = te.person_id),
                '{}'::uuid[]) AS team_ids
FROM core.time_entry te
JOIN core.project p ON p.tenant_id = te.tenant_id AND p.id = te.project_id
""",
    # Issues with a project, as the issue aggregate counts them. An issue is overdue while it
    # is open and its sprint has ended (draft definition of migration 0023).
    "v_drill_issue": """
SELECT i.tenant_id, i.id AS issue_id, i.issue_key, i.issue_type, i.status, i.created_at,
       i.resolved_at, lower(coalesce(i.issue_type, '')) = 'bug' AS is_bug,
       coalesce(sp.end_date < (now() AT TIME ZONE 'Europe/Berlin')::date, false) AS is_overdue,
       i.project_id, p.client_id
FROM core.issue i
JOIN core.project p ON p.tenant_id = i.tenant_id AND p.id = i.project_id
LEFT JOIN core.sprint sp ON sp.tenant_id = i.tenant_id AND sp.id = i.sprint_id
""",
    # The client comes from the company link, as in v_pipeline.
    "v_drill_deal": """
SELECT d.tenant_id, d.id AS deal_id, d.name AS deal_name, d.stage, d.status, d.amount,
       d.currency, d.close_date, co.client_id
FROM core.deal d
LEFT JOIN core.company co ON co.tenant_id = d.tenant_id AND co.id = d.company_id
""",
}


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    for name, select in _VIEWS.items():
        op.execute(f"CREATE VIEW curated.{name} AS {select}")
    op.execute("RESET ROLE")
    names = ", ".join(f"curated.{name}" for name in _VIEWS)
    op.execute(f"GRANT SELECT ON {names} TO aiad_app, aiad_ai")


def downgrade() -> None:
    for name in reversed(_VIEWS):
        op.execute(f"DROP VIEW IF EXISTS curated.{name}")
