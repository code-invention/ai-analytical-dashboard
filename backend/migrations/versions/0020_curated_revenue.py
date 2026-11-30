"""Curated invoice aggregate and the revenue, forecast, margin and unbilled hours views.

REQ-019, REQ-053; draft definitions of PRD 4.3 and OQ-07 (ADR-003).

Revision ID: 0020
Revises: 0019
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0020 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"

TABLE = "curated.agg_invoice_monthly"

# Rebuilt by the worker after each sync. No foreign keys to core: the rows are derived.
# client_id and project_id may be null (an invoice without a project), so uniqueness uses
# an expression index with the nil UUID instead of a primary key.
_TABLE_SQL = """
CREATE TABLE curated.agg_invoice_monthly (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  period_month date NOT NULL,
  client_id uuid,
  project_id uuid,
  currency text NOT NULL,
  net_amount numeric(16, 2) NOT NULL,
  invoice_count integer NOT NULL CHECK (invoice_count > 0)
);
CREATE UNIQUE INDEX agg_invoice_monthly_key_idx ON curated.agg_invoice_monthly
  (tenant_id, period_month, COALESCE(client_id, '00000000-0000-0000-0000-000000000000'),
   COALESCE(project_id, '00000000-0000-0000-0000-000000000000'), currency);
"""

# Revenue = invoiced net amount (MOCO). Drafts and ignored invoices are not invoiced.
_REVENUE_VIEW = """
CREATE VIEW curated.v_revenue AS
SELECT tenant_id, period_month, 'project'::text AS dimension, project_id AS dimension_id,
       currency, sum(net_amount) AS revenue
FROM curated.agg_invoice_monthly WHERE project_id IS NOT NULL GROUP BY 1, 2, 4, 5
UNION ALL
SELECT tenant_id, period_month, 'client', client_id, currency, sum(net_amount)
FROM curated.agg_invoice_monthly WHERE client_id IS NOT NULL GROUP BY 1, 2, 4, 5
"""

# Forecast = planned billing (MOCO), per month and currency.
_FORECAST_VIEW = """
CREATE VIEW curated.v_revenue_forecast AS
SELECT b.tenant_id, b.period_month, 'project'::text AS dimension, b.project_id AS dimension_id,
       b.currency, sum(b.amount) AS forecast_revenue
FROM core.planned_billing b GROUP BY 1, 2, 4, 5
UNION ALL
SELECT b.tenant_id, b.period_month, 'client', p.client_id, b.currency, sum(b.amount)
FROM core.planned_billing b
JOIN core.project p ON p.tenant_id = b.tenant_id AND p.id = b.project_id
WHERE p.client_id IS NOT NULL GROUP BY 1, 2, 4, 5
"""

# Margin = (revenue - booked hours x internal hourly cost) / revenue, per project and month.
# The cost rate valid on the day applies. Hours without a rate cost nothing, so a project
# without rates shows a margin of 100%: Management must keep the rates complete.
# The tables are readable by Management only, so any other user gets no row.
_MARGIN_VIEW = """
CREATE VIEW curated.v_project_margin AS
WITH cost AS (
  SELECT h.tenant_id, date_trunc('month', h.day)::date AS period_month, h.project_id,
         r.currency, sum(h.booked_hours * r.hourly_cost) AS cost
  FROM curated.agg_hours_daily h
  JOIN core.internal_cost_rate r ON r.tenant_id = h.tenant_id AND r.person_id = h.person_id
    AND h.day >= r.valid_from AND (r.valid_to IS NULL OR h.day <= r.valid_to)
  GROUP BY 1, 2, 3, 4),
rev AS (
  SELECT tenant_id, period_month, project_id, currency, sum(net_amount) AS revenue
  FROM curated.agg_invoice_monthly WHERE project_id IS NOT NULL GROUP BY 1, 2, 3, 4)
SELECT COALESCE(rev.tenant_id, cost.tenant_id) AS tenant_id,
       COALESCE(rev.period_month, cost.period_month) AS period_month,
       COALESCE(rev.project_id, cost.project_id) AS project_id,
       COALESCE(rev.currency, cost.currency) AS currency,
       COALESCE(rev.revenue, 0) AS revenue, COALESCE(cost.cost, 0) AS cost,
       COALESCE(rev.revenue, 0) - COALESCE(cost.cost, 0) AS margin_amount,
       round((COALESCE(rev.revenue, 0) - COALESCE(cost.cost, 0))
             / NULLIF(rev.revenue, 0), 4) AS margin
FROM rev FULL JOIN cost ON cost.tenant_id = rev.tenant_id AND cost.period_month = rev.period_month
  AND cost.project_id = rev.project_id AND cost.currency = rev.currency
"""

# Unbilled = billable hours booked after the project's latest invoice date (all of them
# when the project has no invoice). MOCO links no hours to invoices (draft, OQ-07).
_UNBILLED_VIEW = """
CREATE VIEW curated.v_unbilled_hours AS
WITH last_invoice AS (
  SELECT tenant_id, project_id, max(invoice_date) AS last_date
  FROM core.invoice
  WHERE project_id IS NOT NULL AND COALESCE(status, '') NOT IN ('draft', 'ignored')
  GROUP BY 1, 2),
pm AS (
  SELECT h.tenant_id, date_trunc('month', h.day)::date AS period_month, h.project_id,
         sum(h.billable_hours) AS unbilled_hours
  FROM curated.agg_hours_daily h
  LEFT JOIN last_invoice i ON i.tenant_id = h.tenant_id AND i.project_id = h.project_id
  WHERE h.billable_hours > 0 AND (i.last_date IS NULL OR h.day > i.last_date)
  GROUP BY 1, 2, 3)
SELECT tenant_id, period_month, 'project'::text AS dimension, project_id AS dimension_id,
       unbilled_hours
FROM pm
UNION ALL
SELECT pm.tenant_id, pm.period_month, 'client', p.client_id, sum(pm.unbilled_hours)
FROM pm JOIN core.project p ON p.tenant_id = pm.tenant_id AND p.id = pm.project_id
WHERE p.client_id IS NOT NULL GROUP BY 1, 2, 4
"""  # noqa: S608

_VIEWS = ("v_revenue", "v_revenue_forecast", "v_project_margin", "v_unbilled_hours")


def upgrade() -> None:
    op.execute(_TABLE_SQL)
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {TABLE} FROM aiad_app, aiad_ai, aiad_worker")
    # As on the hours tables (0014): no policy names app or AI, so they read no row directly.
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
    # Views run as their owner; the policies on core.invoice, planned_billing and
    # internal_cost_rate give the owner rows for Management only (REQ-019, REQ-053).
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    for sql in (_REVENUE_VIEW, _FORECAST_VIEW, _MARGIN_VIEW, _UNBILLED_VIEW):
        op.execute(sql)
    op.execute("RESET ROLE")


def downgrade() -> None:
    for view in reversed(_VIEWS):
        op.execute(f"DROP VIEW IF EXISTS curated.{view}")
    op.execute(f"DROP TABLE IF EXISTS {TABLE}")
