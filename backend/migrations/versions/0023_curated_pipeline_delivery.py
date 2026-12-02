"""Curated issue aggregate and the views v_pipeline and v_delivery_health.

REQ-019, REQ-029, REQ-031; draft definitions of PRD 4.3 (ADR-003). The views run as
aiad_curated_owner, so RLS of the core tables applies to that owner: Management of the session
tenant only. aiad_app and aiad_ai get SELECT from the default privileges of migration 0001.

Revision ID: 0023
Revises: 0022
"""

from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0023 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"
TABLE = "curated.agg_issue_daily"

# One row per project and day since the project's first issue: the state at the end of that day.
# An issue is overdue while it is open and its sprint has ended (core.issue has no due date).
# No foreign keys to core: the rows are derived and rebuilt by the worker after each sync.
_TABLE_SQL = """
CREATE TABLE curated.agg_issue_daily (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  day date NOT NULL,
  project_id uuid NOT NULL,
  open_issues integer NOT NULL CHECK (open_issues >= 0),
  overdue_issues integer NOT NULL CHECK (overdue_issues >= 0),
  open_bugs integer NOT NULL CHECK (open_bugs >= 0),
  open_bug_age_days_sum integer NOT NULL CHECK (open_bug_age_days_sum >= 0),
  oldest_open_bug_age_days integer CHECK (oldest_open_bug_age_days >= 0),
  PRIMARY KEY (tenant_id, day, project_id)
)
"""

# HubSpot deals per pipeline stage, client and owner. The client comes from the company link;
# a deal without a company or link has no client. Amounts are summed per currency.
_PIPELINE_VIEW = """
CREATE VIEW curated.v_pipeline AS
SELECT d.tenant_id, d.pipeline, d.stage, d.status, c.client_id, d.company_id, d.owner_id,
       d.currency, count(*) AS deal_count, coalesce(sum(d.amount), 0) AS total_amount
FROM core.deal d
LEFT JOIN core.company c ON c.tenant_id = d.tenant_id AND c.id = d.company_id
GROUP BY d.tenant_id, d.pipeline, d.stage, d.status, c.client_id, d.company_id, d.owner_id,
         d.currency
"""

# Issue figures come from the latest snapshot day of each project. Sprint completion uses the
# project's latest sprint that has started by that day (by end date): resolved issues /
# issues in that sprint.
_DELIVERY_VIEW = """
CREATE VIEW curated.v_delivery_health AS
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
       round(l.open_bug_age_days_sum::numeric / NULLIF(l.open_bugs, 0), 1) AS avg_open_bug_age_days
FROM latest l
LEFT JOIN done d ON d.tenant_id = l.tenant_id AND d.project_id = l.project_id
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_delivery_health IS 'Draft definition. Overdue issue: open and "
    "its sprint has ended. overdue_share = overdue / open issues. Sprint completion: resolved "
    "issues / all issues of the latest started sprint of the project. Open bug: issue_type Bug, "
    "unresolved; age in days since creation, as of as_of_day.'"
)


def upgrade() -> None:
    op.execute(_TABLE_SQL)
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {TABLE} FROM aiad_app, aiad_ai, aiad_worker")
    # SELECT for app and AI as on every curated object (REQ-067), but no policy names them:
    # RLS gives them no row. They read the views, which run as the view owner.
    op.execute(f"GRANT SELECT ON {TABLE} TO aiad_app, aiad_ai")
    op.execute(f"GRANT SELECT, INSERT, DELETE ON {TABLE} TO aiad_worker")
    for command, clause in (
        ("SELECT", f"USING ({TENANT_MATCH})"),
        ("INSERT", f"WITH CHECK ({TENANT_MATCH})"),
        ("DELETE", f"USING ({TENANT_MATCH})"),
    ):
        op.execute(
            f"CREATE POLICY worker_{command.lower()} ON {TABLE} "
            f"FOR {command} TO aiad_worker {clause}"
        )
    op.execute(
        f"CREATE POLICY tenant_management_read ON {TABLE} FOR SELECT "
        f"TO aiad_curated_owner USING ({TENANT_MATCH} AND {MANAGEMENT})"
    )
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_PIPELINE_VIEW)
    op.execute(_DELIVERY_VIEW)
    op.execute(_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_delivery_health")
    op.execute("DROP VIEW IF EXISTS curated.v_pipeline")
    op.execute(f"DROP TABLE IF EXISTS {TABLE}")
