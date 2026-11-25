"""Curated hours aggregates and the utilization, billable ratio and budget burn views.

REQ-019, REQ-066, REQ-071; draft definitions of PRD 4.3 and OQ-07 (ADR-003).

Revision ID: 0014
Revises: 0013
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0014 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"

TABLES = ("curated.agg_hours_daily", "curated.agg_capacity_daily")

# Tables belong to aiad_owner; the worker rebuilds them after each sync (outbox event).
# No foreign keys to core: the rows are derived and rebuilt, so a core change cannot be blocked.
_TABLES_SQL = """
CREATE TABLE curated.agg_hours_daily (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  day date NOT NULL,
  person_id uuid NOT NULL,
  project_id uuid NOT NULL,
  booked_hours numeric(10, 2) NOT NULL CHECK (booked_hours >= 0),
  billable_hours numeric(10, 2) NOT NULL CHECK (billable_hours >= 0),
  PRIMARY KEY (tenant_id, day, person_id, project_id)
);
CREATE INDEX agg_hours_daily_project_idx ON curated.agg_hours_daily (tenant_id, project_id, day);
-- Contract hours minus absences per working day (draft definition, OQ-07).
CREATE TABLE curated.agg_capacity_daily (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  day date NOT NULL,
  person_id uuid NOT NULL,
  available_hours numeric(10, 2) NOT NULL CHECK (available_hours >= 0),
  PRIMARY KEY (tenant_id, day, person_id)
);
"""

_MONTH = "date_trunc('month', {col})::date"
_TEAM_JOIN = "JOIN core.team_member tm ON tm.tenant_id = h.tenant_id AND tm.person_id = h.person_id"
_CLIENT_JOIN = (
    "JOIN core.project p ON p.tenant_id = h.tenant_id AND p.id = h.project_id"
    " AND p.client_id IS NOT NULL"
)
# Dimension id expression and the join that makes it available on an hours row.
_DIMENSIONS = {
    "person": ("h.person_id", ""),
    "team": ("tm.team_id", _TEAM_JOIN),
    "client": ("p.client_id", _CLIENT_JOIN),
    "project": ("h.project_id", ""),
}


def _billable_ratio_view() -> str:
    month = _MONTH.format(col="h.day")
    parts = [
        f"SELECT h.tenant_id, {month} AS period_month, '{name}'::text AS dimension,"  # noqa: S608
        f" {expr} AS dimension_id, sum(h.booked_hours) AS booked_hours,"
        f" sum(h.billable_hours) AS billable_hours,"
        f" round(sum(h.billable_hours) / NULLIF(sum(h.booked_hours), 0), 4) AS billable_ratio"
        f" FROM curated.agg_hours_daily h {join} GROUP BY 1, 2, 4"
        for name, (expr, join) in _DIMENSIONS.items()
    ]
    return "CREATE VIEW curated.v_billable_ratio AS " + " UNION ALL ".join(parts)


_UTILIZATION_VIEW = f"""
CREATE VIEW curated.v_utilization AS
WITH pm AS (
  SELECT tenant_id, period_month, person_id,
         sum(booked_hours) AS booked_hours, sum(available_hours) AS available_hours
  FROM (
    SELECT tenant_id, {_MONTH.format(col="day")} AS period_month, person_id,
           booked_hours, 0::numeric AS available_hours FROM curated.agg_hours_daily
    UNION ALL
    SELECT tenant_id, {_MONTH.format(col="day")}, person_id, 0, available_hours
    FROM curated.agg_capacity_daily) u
  GROUP BY 1, 2, 3)
SELECT h.tenant_id, h.period_month, 'person'::text AS dimension, h.person_id AS dimension_id,
       h.booked_hours, h.available_hours,
       round(h.booked_hours / NULLIF(h.available_hours, 0), 4) AS utilization
FROM pm h
UNION ALL
SELECT h.tenant_id, h.period_month, 'team', tm.team_id,
       sum(h.booked_hours), sum(h.available_hours),
       round(sum(h.booked_hours) / NULLIF(sum(h.available_hours), 0), 4)
FROM pm h {_TEAM_JOIN} GROUP BY 1, 2, 4
"""  # noqa: S608

# Burn = cumulative booked hours / budget hours (hours basis; the value basis waits for OQ-07).
# A client row's booked_hours counts all its projects. Its cumulative value and burn use only
# projects with an hours budget, in numerator and denominator.
# Rows exist only for months with bookings: a consumer takes the latest month <= the period.
_BURN_VIEW = f"""
CREATE VIEW curated.v_budget_burn AS
WITH bud AS (
  SELECT tenant_id, project_id, sum(budget_hours) AS budget_hours
  FROM core.budget WHERE budget_hours IS NOT NULL GROUP BY 1, 2),
pm AS (
  SELECT h.tenant_id, h.project_id, p.client_id, {_MONTH.format(col="h.day")} AS period_month,
         sum(h.booked_hours) AS booked_hours,
         EXISTS (SELECT 1 FROM bud WHERE bud.tenant_id = h.tenant_id
                 AND bud.project_id = h.project_id) AS budgeted
  FROM curated.agg_hours_daily h
  JOIN core.project p ON p.tenant_id = h.tenant_id AND p.id = h.project_id
  GROUP BY 1, 2, 3, 4, 6),
proj AS (
  SELECT tenant_id, project_id, period_month, booked_hours,
         sum(booked_hours) OVER (PARTITION BY tenant_id, project_id ORDER BY period_month)
           AS cumulative_booked_hours
  FROM pm),
cli AS (
  SELECT tenant_id, client_id, period_month, sum(booked_hours) AS booked_hours,
         sum(sum(booked_hours) FILTER (WHERE budgeted))
           OVER (PARTITION BY tenant_id, client_id ORDER BY period_month)
           AS cumulative_booked_hours
  FROM pm WHERE client_id IS NOT NULL GROUP BY 1, 2, 3),
cli_bud AS (
  SELECT p.tenant_id, p.client_id, sum(b.budget_hours) AS budget_hours
  FROM bud b JOIN core.project p ON p.tenant_id = b.tenant_id AND p.id = b.project_id
  WHERE p.client_id IS NOT NULL GROUP BY 1, 2)
SELECT x.tenant_id, x.period_month, 'project'::text AS dimension, x.project_id AS dimension_id,
       x.booked_hours, x.cumulative_booked_hours, b.budget_hours,
       round(x.cumulative_booked_hours / NULLIF(b.budget_hours, 0), 4) AS budget_burn
FROM proj x LEFT JOIN bud b ON b.tenant_id = x.tenant_id AND b.project_id = x.project_id
UNION ALL
SELECT c.tenant_id, c.period_month, 'client', c.client_id, c.booked_hours,
       coalesce(c.cumulative_booked_hours, 0), b.budget_hours,
       round(coalesce(c.cumulative_booked_hours, 0) / NULLIF(b.budget_hours, 0), 4)
FROM cli c LEFT JOIN cli_bud b ON b.tenant_id = c.tenant_id AND b.client_id = c.client_id
"""  # noqa: S608

_BURN_COMMENT = (
    "COMMENT ON VIEW curated.v_budget_burn IS 'Sparse: a month without bookings has no row. "
    "For a period, take the cumulative value of the latest period_month <= the period. "
    "Client rows: booked_hours counts all projects; cumulative_booked_hours and budget_burn "
    "count only projects with an hours budget.'"
)

_VIEWS = ("v_utilization", "v_billable_ratio", "v_budget_burn")


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM aiad_app, aiad_ai, aiad_worker")
        # SELECT for app and AI as on every curated object (REQ-067), but no policy names
        # them: RLS gives them no row. They read the views, which run as the view owner.
        op.execute(f"GRANT SELECT ON {table} TO aiad_app, aiad_ai")
        # The worker rebuilds one tenant at a time; the view owner reads for Management only.
        op.execute(f"GRANT SELECT, INSERT, DELETE ON {table} TO aiad_worker")
        for command, clause in (
            ("SELECT", f"USING ({TENANT_MATCH})"),
            ("INSERT", f"WITH CHECK ({TENANT_MATCH})"),
            ("DELETE", f"USING ({TENANT_MATCH})"),
        ):
            op.execute(
                f"CREATE POLICY worker_{command.lower()} ON {table} "
                f"FOR {command} TO aiad_worker {clause}"
            )
        op.execute(
            f"CREATE POLICY tenant_management_read ON {table} FOR SELECT "
            f"TO aiad_curated_owner USING ({TENANT_MATCH} AND {MANAGEMENT})"
        )
    # Views run with their owner's rights. aiad_app and aiad_ai get SELECT only, from the
    # default privileges of aiad_curated_owner (migration 0001) (REQ-019).
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_billable_ratio_view())
    op.execute(_UTILIZATION_VIEW)
    op.execute(_BURN_VIEW)
    op.execute(_BURN_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    for view in reversed(_VIEWS):
        op.execute(f"DROP VIEW IF EXISTS curated.{view}")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table}")
