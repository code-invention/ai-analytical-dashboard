"""One prebuilt dashboard: the Management Overview. Delivery health with project names.

Tech Lead, 2026-12-15 (REQ-029, REQ-031). After the MOCO scope decision the Capacity and
Delivery dashboard showed the widgets of the Management Overview once more. Its one own widget,
delivery health per project, moves to the Management Overview.

`curated.v_delivery_health` gets the name of the project, so the table shows names, not IDs.
The new column is last, so CREATE OR REPLACE VIEW works and `curated.v_client_360` keeps
reading the view.

Only the dashboards of the system owner change: a copy that a user made stays. SQL is inline
on purpose: a later code change must not alter what 0060 does.

Revision ID: 0060
Revises: 0059
"""

from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None

# The view of migration 0023 with `project_name` as the last column.
_DELIVERY_VIEW = """
CREATE OR REPLACE VIEW curated.v_delivery_health AS
WITH latest AS (
  SELECT DISTINCT ON (tenant_id, project_id) *
  FROM curated.agg_issue_daily ORDER BY tenant_id, project_id, day DESC),
spr AS (
  SELECT DISTINCT ON (sp.tenant_id, sp.project_id) sp.tenant_id, sp.project_id, sp.id AS sprint_id
  FROM core.sprint sp
  JOIN latest l ON l.tenant_id = sp.tenant_id AND l.project_id = sp.project_id
  WHERE sp.start_date <= l.day OR lower(sp.state) IN ('active', 'closed')
  ORDER BY sp.tenant_id, sp.project_id, sp.end_date DESC NULLS LAST,
           sp.start_date DESC NULLS LAST, sp.id),
done AS (
  SELECT s.tenant_id, s.project_id, s.sprint_id, count(i.id) AS sprint_issues,
         count(i.resolved_at) AS sprint_resolved
  FROM spr s LEFT JOIN core.issue i ON i.tenant_id = s.tenant_id AND i.sprint_id = s.sprint_id
  GROUP BY 1, 2, 3)
SELECT l.tenant_id, l.project_id, l.day AS as_of_day, l.open_issues, l.overdue_issues,
       round(l.overdue_issues::numeric / NULLIF(l.open_issues, 0), 4) AS overdue_share,
       d.sprint_id, d.sprint_issues, d.sprint_resolved,
       round(d.sprint_resolved::numeric / NULLIF(d.sprint_issues, 0), 4) AS sprint_completion,
       l.open_bugs, l.oldest_open_bug_age_days,
       round(l.open_bug_age_days_sum::numeric / NULLIF(l.open_bugs, 0), 1) AS avg_open_bug_age_days,
       p.name AS project_name
FROM latest l
LEFT JOIN done d ON d.tenant_id = l.tenant_id AND d.project_id = l.project_id
LEFT JOIN core.project p ON p.tenant_id = l.tenant_id AND p.id = l.project_id
"""

# The prebuilt dashboards of a tenant belong to its system user (migration 0041).
_SYSTEM_OWNER = """
  o.tenant_id = d.tenant_id AND o.user_id = d.owner_id
  AND o.entra_object_id = 'system:prebuilt-dashboards'
"""
# The widgets and the shares of the dashboard go with it (ON DELETE CASCADE).
_DROP_CAPACITY = f"""
DELETE FROM app.dashboard d USING app.user_account o
WHERE {_SYSTEM_OWNER} AND d.title = 'Capacity and Delivery'
"""  # noqa: S608
_PER_PROJECT = f"""
UPDATE app.widget w
SET updated_at = now(),
    spec = w.spec || jsonb_build_object(
      'title', 'Delivery health per project',
      'query', (w.spec->'query') || '{{"dimensions": ["project"]}}'::jsonb,
      'layout', (w.spec->'layout') || '{{"h": 5}}'::jsonb)
FROM app.dashboard d, app.user_account o
WHERE w.dashboard_id = d.id AND w.tenant_id = d.tenant_id
  AND {_SYSTEM_OWNER} AND d.title = 'Management Overview'
  AND w.spec->>'title' = 'Delivery health' AND w.spec->'query'->>'metric' = 'delivery_health'
"""  # noqa: S608


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_DELIVERY_VIEW)
    op.execute("RESET ROLE")
    op.execute(_DROP_CAPACITY)
    op.execute(_PER_PROJECT)


def downgrade() -> None:
    # The deleted dashboard and the old widget do not come back. The column `project_name`
    # stays: a view cannot lose a column while `curated.v_client_360` reads the view.
    pass
