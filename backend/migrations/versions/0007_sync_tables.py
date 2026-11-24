"""Connector config, sync cursors and sync run log with RLS (architecture 3.1, section 5).

Revision ID: 0007
Revises: 0006

Numbered after development's head at the time of writing; renumber if another 0007 merges first.
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TABLES = ("connector", "sync_cursor", "sync_run")

# Policy SQL is inline on purpose: a later code change must not alter what 0007 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN_OR_MANAGEMENT = (
    "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin', 'management']"
)

_TABLES_SQL = """
CREATE TABLE app.connector (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  enabled boolean NOT NULL DEFAULT false,
  config jsonb NOT NULL DEFAULT '{}'::jsonb,
  filters jsonb NOT NULL DEFAULT '{}'::jsonb,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source)
);
-- One checkpoint per connector and job type (REQ-007 resume).
CREATE TABLE app.sync_cursor (
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  source text NOT NULL,
  job_type text NOT NULL CHECK (job_type IN ('backfill', 'incremental')),
  cursor_value jsonb NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source, job_type),
  FOREIGN KEY (tenant_id, source) REFERENCES app.connector (tenant_id, source) ON DELETE CASCADE
);
-- error holds the exception class only, never record content (architecture section 10).
CREATE TABLE app.sync_run (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  job_type text NOT NULL CHECK (job_type IN ('backfill', 'incremental', 'reconcile')),
  started_at timestamptz NOT NULL DEFAULT now(),
  ended_at timestamptz,
  records_read integer NOT NULL DEFAULT 0 CHECK (records_read >= 0),
  records_written integer NOT NULL DEFAULT 0 CHECK (records_written >= 0),
  records_unchanged integer NOT NULL DEFAULT 0 CHECK (records_unchanged >= 0),
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'success', 'failed')),
  error text,
  CHECK ((status = 'running') = (ended_at IS NULL)),
  CHECK ((status = 'failed') = (error IS NOT NULL))
);
CREATE INDEX sync_run_source_started_idx ON app.sync_run (tenant_id, source, started_at DESC);
"""


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        op.execute(f"ALTER TABLE app.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE app.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY worker_all ON app.{table} FOR ALL TO aiad_worker "
            f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"
        )
    # Default privileges gave aiad_app read/write on app; narrow them. The worker owns the
    # sync tables, the API reads the run log and edits connector settings (REQ-058, REQ-010).
    op.execute("REVOKE ALL ON app.sync_cursor, app.sync_run FROM aiad_app")
    op.execute("GRANT SELECT ON app.sync_run TO aiad_app")
    op.execute("GRANT SELECT ON app.connector TO aiad_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE ON app.sync_run TO aiad_worker")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON app.sync_cursor TO aiad_worker")
    op.execute(
        f"CREATE POLICY admin_rw ON app.connector FOR ALL TO aiad_app "
        f"USING ({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT}) "
        f"WITH CHECK ({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT})"
    )
    op.execute(
        f"CREATE POLICY admin_read ON app.sync_run FOR SELECT TO aiad_app "
        f"USING ({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT})"
    )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS app.{table}")
