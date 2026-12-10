"""Project risk thresholds and the view curated.v_project_risk (AIAD-227, REQ-032).

`app.risk_threshold` holds one row per tenant with the two Jira rule thresholds, in percent.
Only Management of the tenant reads or writes it. A tenant without a row uses the defaults of
REQ-032 (overdue above 20%, sprint completion below 70%); the view applies them.

The view runs as aiad_curated_owner, so row-level security of the core tables applies to it:
Management of the session tenant only. Rules (Jira only; budget burn and margin are deferred):
- Overdue: an open issue (not resolved) whose sprint has ended (end date before today, Berlin
  time; core.issue has no due date). Base: all open issues of the project. A project without an
  open issue has no overdue share and is not flagged by this rule.
- Sprint completion: resolved issues / all issues of the last closed sprint of the project
  (latest end date). A project without a closed sprint, or with an empty one, has no value and
  is not flagged by this rule.
  Known limitation: an issue counts for the sprint it is in now. The Jira mapping moves a
  carried-over unfinished issue to its newer sprint, so it leaves the closed sprint, and an
  issue resolved after the sprint end still counts as resolved. Both can make the value too
  high (as in curated.v_delivery_health, 0023). A correct count needs the sprint history.

Revision ID: 0057
Revises: 0056
"""

from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0057 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"

_TABLE_SQL = """
CREATE TABLE app.risk_threshold (
  tenant_id text PRIMARY KEY CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  overdue_share_percent numeric(5, 2) NOT NULL DEFAULT 20
    CHECK (overdue_share_percent >= 1 AND overdue_share_percent <= 100),
  sprint_completion_percent numeric(5, 2) NOT NULL DEFAULT 70
    CHECK (sprint_completion_percent >= 1 AND sprint_completion_percent <= 100),
  updated_at timestamptz NOT NULL DEFAULT now()
)
"""

_VIEW_SQL = """
CREATE VIEW curated.v_project_risk AS
WITH today AS (SELECT (now() AT TIME ZONE 'Europe/Berlin')::date AS d),
open_issue AS (
  SELECT i.tenant_id, i.project_id, count(*) AS open_issues,
         count(*) FILTER (WHERE sp.end_date < (SELECT d FROM today)) AS overdue_issues
  FROM core.issue i
  LEFT JOIN core.sprint sp ON sp.tenant_id = i.tenant_id AND sp.id = i.sprint_id
  WHERE i.project_id IS NOT NULL AND i.resolved_at IS NULL
  GROUP BY 1, 2),
last_closed AS (
  SELECT DISTINCT ON (sp.tenant_id, sp.project_id) sp.tenant_id, sp.project_id,
         sp.id AS sprint_id
  FROM core.sprint sp
  WHERE sp.project_id IS NOT NULL AND lower(sp.state) = 'closed'
  ORDER BY sp.tenant_id, sp.project_id, sp.end_date DESC NULLS LAST,
           sp.start_date DESC NULLS LAST, sp.id),
sprint_done AS (
  SELECT c.tenant_id, c.project_id, c.sprint_id, count(i.id) AS sprint_issues,
         count(i.resolved_at) AS sprint_resolved
  FROM last_closed c
  LEFT JOIN core.issue i ON i.tenant_id = c.tenant_id AND i.sprint_id = c.sprint_id
  GROUP BY 1, 2, 3),
measured AS (
  SELECT p.tenant_id, p.id AS project_id, p.name AS project_name,
         coalesce(o.open_issues, 0) AS open_issues,
         coalesce(o.overdue_issues, 0) AS overdue_issues,
         round(100.0 * o.overdue_issues / NULLIF(o.open_issues, 0), 2) AS overdue_percent,
         d.sprint_id, d.sprint_issues, d.sprint_resolved,
         round(100.0 * d.sprint_resolved / NULLIF(d.sprint_issues, 0), 2)
           AS sprint_completion_percent,
         coalesce(t.overdue_share_percent, 20) AS overdue_threshold_percent,
         coalesce(t.sprint_completion_percent, 70) AS sprint_completion_threshold_percent
  FROM core.project p
  LEFT JOIN open_issue o ON o.tenant_id = p.tenant_id AND o.project_id = p.id
  LEFT JOIN sprint_done d ON d.tenant_id = p.tenant_id AND d.project_id = p.id
  LEFT JOIN app.risk_threshold t ON t.tenant_id = p.tenant_id)
SELECT m.*,
       coalesce(m.overdue_percent > m.overdue_threshold_percent, false) AS overdue_flag,
       coalesce(m.sprint_completion_percent < m.sprint_completion_threshold_percent, false)
         AS sprint_completion_flag
FROM measured m
"""


def upgrade() -> None:
    t = "app.risk_threshold"
    op.execute(_TABLE_SQL)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {t} TO aiad_app")
    op.execute(f"GRANT SELECT ON {t} TO aiad_curated_owner")
    manager = f"({TENANT_MATCH} AND {MANAGEMENT})"
    op.execute(f"CREATE POLICY management_select ON {t} FOR SELECT TO aiad_app USING ({manager})")
    op.execute(
        f"CREATE POLICY management_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({manager})"
    )
    op.execute(
        f"CREATE POLICY management_update ON {t} FOR UPDATE TO aiad_app"
        f" USING ({manager}) WITH CHECK ({manager})"
    )
    # The view owner reads the tenant's row; the view's own caller is Management through core RLS.
    op.execute(
        f"CREATE POLICY view_owner_select ON {t} FOR SELECT TO aiad_curated_owner"
        f" USING ({TENANT_MATCH})"
    )
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW_SQL)
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_project_risk TO aiad_app, aiad_ai")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_project_risk")
    op.execute("DROP TABLE IF EXISTS app.risk_threshold")
