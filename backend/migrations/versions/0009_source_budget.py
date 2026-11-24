"""Request budget per tenant and source, with RLS (REQ-011, architecture section 5).

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0007 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN_OR_MANAGEMENT = (
    "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin', 'management']"
)

_SQL = """
CREATE TABLE app.source_budget (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  window_limit integer NOT NULL CHECK (window_limit > 0),
  window_seconds integer NOT NULL CHECK (window_seconds > 0),
  requests_in_window integer NOT NULL DEFAULT 0 CHECK (requests_in_window >= 0),
  remaining integer CHECK (remaining >= 0),
  throttled_until timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source)
);
"""


def upgrade() -> None:
    op.execute(_SQL)
    op.execute("ALTER TABLE app.source_budget ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.source_budget FORCE ROW LEVEL SECURITY")
    # One policy per command, matching the grants; no FOR ALL policy for the worker.
    using, check = f"USING ({TENANT_MATCH})", f"WITH CHECK ({TENANT_MATCH})"
    op.execute(
        f"CREATE POLICY worker_select ON app.source_budget FOR SELECT TO aiad_worker {using}"
    )
    op.execute(
        f"CREATE POLICY worker_insert ON app.source_budget FOR INSERT TO aiad_worker {check}"
    )
    op.execute(
        f"CREATE POLICY worker_update ON app.source_budget FOR UPDATE TO aiad_worker "
        f"{using} {check}"
    )
    # The worker writes the budget; the sync overview reads it (Admin and Management only).
    op.execute("REVOKE ALL ON app.source_budget FROM aiad_app")
    op.execute("GRANT SELECT ON app.source_budget TO aiad_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON app.source_budget TO aiad_worker")
    op.execute(
        f"CREATE POLICY admin_read ON app.source_budget FOR SELECT TO aiad_app "
        f"USING ({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.source_budget")
