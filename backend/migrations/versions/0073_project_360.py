"""Curated view v_project_360: the figures of the source projects that link to an AIAD project.

AIAD-537. The apps join at the AIAD project (`core.project`, source `aiad`). The view has one
row for each AIAD project and each MOCO, Jira or Asana project that has a confirmed link to it
(`core.source_ref`), with the figures of that app: the hours of the last 30 days (MOCO), the
open and the overdue issues (Jira), the open and the overdue tasks (Asana). A figure of another
app is NULL in the row, so a sum over the rows of a project is NULL for an app without a link.

The view runs as aiad_curated_owner, so the row-level security of the core tables applies:
Management of the session tenant only. It holds counts, hours and project names, and no person.

Revision ID: 0073
Revises: 0072
"""

from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None

# View SQL is inline on purpose: a later code change must not alter what 0073 does.
# "Today" is the date in Europe/Berlin, as in the overdue rule of `curated.v_work_item`.
_VIEW = """
CREATE VIEW curated.v_project_360 AS
SELECT p.tenant_id, p.id AS project_id, p.name AS project_name, r.source,
       sp.name AS source_project_name,
       CASE WHEN r.source = 'moco' THEN (
         SELECT COALESCE(sum(te.hours), 0) FROM core.time_entry te
         WHERE te.tenant_id = sp.tenant_id AND te.project_id = sp.id
           AND te.entry_date > (now() AT TIME ZONE 'Europe/Berlin')::date - 30
           AND te.entry_date <= (now() AT TIME ZONE 'Europe/Berlin')::date) END AS hours_30d,
       CASE WHEN r.source = 'jira' THEN COALESCE(h.open_issues, 0) END AS open_issues,
       CASE WHEN r.source = 'jira' THEN COALESCE(h.overdue_issues, 0) END AS overdue_issues,
       CASE WHEN r.source = 'asana' THEN t.open_tasks END AS open_tasks,
       CASE WHEN r.source = 'asana' THEN t.overdue_tasks END AS overdue_tasks
FROM core.project p
JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
  AND r.entity_id = p.id AND r.source IN ('moco', 'jira', 'asana')
JOIN core.project sp ON sp.tenant_id = r.tenant_id AND sp.source = r.source
  AND sp.source_id = r.source_id
LEFT JOIN curated.v_delivery_health h ON r.source = 'jira' AND h.tenant_id = sp.tenant_id
  AND h.project_id = sp.id
LEFT JOIN LATERAL (
  SELECT count(*) FILTER (WHERE NOT w.completed) AS open_tasks,
         count(*) FILTER (WHERE w.is_overdue) AS overdue_tasks
  FROM curated.v_work_item w
  WHERE w.tenant_id = sp.tenant_id AND w.project_id = sp.id
) t ON r.source = 'asana'
WHERE p.source = 'aiad'
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_project_360 IS 'One row for each AIAD project and each MOCO, "
    "Jira or Asana project that links to it. hours_30d: the MOCO hours of the last 30 days. "
    "open_issues and overdue_issues: the Jira figures of the delivery health. open_tasks and "
    "overdue_tasks: the Asana tasks. A figure of another app is NULL. No person.'"
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute(_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_project_360")
