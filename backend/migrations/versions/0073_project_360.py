"""Curated view v_project_360: the figures of the apps that link to an AIAD project.

AIAD-537. The apps join at the AIAD project (`core.project`, source `aiad`). The view has one
row for each AIAD project and each app (MOCO, Jira or Asana) with a confirmed link to it
(`core.source_ref`), with the figures of that app over all its linked projects: the hours of
the last 30 days (MOCO), the open and the overdue issues (Jira), the open and the overdue tasks
(Asana). A figure of another app is NULL in the row, so a sum over the rows of a project is NULL
for an app without a link.

The grain is the app and not the linked project, because an Asana task can be in two projects.
With one row for each linked Asana project, the sum of a project would count such a task twice.
The view counts distinct tasks over the linked Asana projects, as the totals of the task
metrics do. A time entry and an issue have one project, so their figures are plain sums.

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
WITH link AS (
  SELECT p.tenant_id, p.id AS project_id, p.name AS project_name, r.source,
         array_agg(sp.id) AS source_project_ids,
         string_agg(sp.name, ', ' ORDER BY sp.name, sp.id) AS source_project_names
  FROM core.project p
  JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
    AND r.entity_id = p.id AND r.source IN ('moco', 'jira', 'asana')
  JOIN core.project sp ON sp.tenant_id = r.tenant_id AND sp.source = r.source
    AND sp.source_id = r.source_id
  WHERE p.source = 'aiad'
  GROUP BY p.tenant_id, p.id, p.name, r.source
)
SELECT l.tenant_id, l.project_id, l.project_name, l.source, l.source_project_names,
       m.hours_30d, j.open_issues, j.overdue_issues, t.open_tasks, t.overdue_tasks
FROM link l
LEFT JOIN LATERAL (
  SELECT COALESCE(sum(te.hours), 0) AS hours_30d
  FROM core.time_entry te
  WHERE te.tenant_id = l.tenant_id AND te.project_id = ANY(l.source_project_ids)
    AND te.entry_date > (now() AT TIME ZONE 'Europe/Berlin')::date - 30
    AND te.entry_date <= (now() AT TIME ZONE 'Europe/Berlin')::date
) m ON l.source = 'moco'
LEFT JOIN LATERAL (
  SELECT COALESCE(sum(h.open_issues), 0) AS open_issues,
         COALESCE(sum(h.overdue_issues), 0) AS overdue_issues
  FROM curated.v_delivery_health h
  WHERE h.tenant_id = l.tenant_id AND h.project_id = ANY(l.source_project_ids)
) j ON l.source = 'jira'
LEFT JOIN LATERAL (
  SELECT count(DISTINCT w.work_item_id) FILTER (WHERE NOT w.completed) AS open_tasks,
         count(DISTINCT w.work_item_id) FILTER (WHERE w.is_overdue) AS overdue_tasks
  FROM curated.v_work_item w
  WHERE w.tenant_id = l.tenant_id AND w.project_id = ANY(l.source_project_ids)
) t ON l.source = 'asana'
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_project_360 IS 'One row for each AIAD project and each app (MOCO, "
    "Jira or Asana) that links to it, with the names of the linked projects of that app. "
    "hours_30d: the MOCO hours of the last 30 days. open_issues and overdue_issues: the Jira "
    "figures of the delivery health. open_tasks and overdue_tasks: the Asana tasks; a task of "
    "two linked Asana projects counts once. A figure of another app is NULL. No person.'"
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute(_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_project_360")
