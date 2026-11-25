"""Job queue app.job with fair lanes (ADR-007, architecture 3.2 and 5).

Revision ID: 0010
Revises: 0009
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what this migration does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
RETENTION = "interval '7 days'"

_TABLE_SQL = """
CREATE TABLE app.job (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  lane text NOT NULL CHECK (lane IN ('high', 'low')),
  kind text NOT NULL CHECK (kind <> ''),
  payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  dedupe_key text CHECK (dedupe_key <> ''),
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
  run_after timestamptz NOT NULL DEFAULT now(),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  max_attempts integer NOT NULL DEFAULT 5 CHECK (max_attempts > 0),
  locked_by text,
  locked_until timestamptz,
  started_at timestamptz,
  finished_at timestamptz,
  last_error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((status = 'running') = (locked_until IS NOT NULL)),
  CHECK ((status IN ('done', 'failed')) = (finished_at IS NOT NULL))
);
-- One open job per dedupe key and tenant: a second enqueue of the same work is a no-op.
CREATE UNIQUE INDEX job_dedupe_open_idx ON app.job (tenant_id, dedupe_key)
  WHERE dedupe_key IS NOT NULL AND status IN ('queued', 'running');
CREATE INDEX job_ready_idx ON app.job (lane, run_after) WHERE status IN ('queued', 'running');
-- Serves the last_served_at lookup per (tenant, lane).
CREATE INDEX job_served_idx ON app.job (tenant_id, lane, started_at DESC);
"""


# Returns every tenant, onboarding ones included; the scheduler decides which to serve.
_TENANTS_FN = """
CREATE FUNCTION app.worker_tenants() RETURNS SETOF text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$ SELECT tenant_id FROM app.tenant ORDER BY tenant_id $$;
"""


def upgrade() -> None:
    op.execute(_TABLE_SQL)
    op.execute("ALTER TABLE app.job ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.job FORCE ROW LEVEL SECURITY")
    # No FOR ALL policy (review finding 1, PR #5): one policy per command.
    op.execute("REVOKE ALL ON app.job FROM aiad_app")
    op.execute("GRANT SELECT ON app.job TO aiad_app")
    op.execute(
        "GRANT INSERT (tenant_id, lane, kind, payload, dedupe_key, run_after)"
        " ON app.job TO aiad_app"
    )
    op.execute(f"CREATE POLICY app_select ON app.job FOR SELECT TO aiad_app USING ({TENANT_MATCH})")
    op.execute(
        f"CREATE POLICY app_insert ON app.job FOR INSERT TO aiad_app "
        f"WITH CHECK ({TENANT_MATCH} AND status = 'queued')"
    )
    # The worker dequeues across tenants; it sets the job's tenant before any data work.
    op.execute("GRANT SELECT, INSERT, DELETE ON app.job TO aiad_worker")
    # tenant_id, kind and payload stay fixed after enqueue.
    op.execute(
        "GRANT UPDATE (status, attempts, run_after, locked_by, locked_until, started_at,"
        " finished_at, last_error) ON app.job TO aiad_worker"
    )
    op.execute("CREATE POLICY worker_select ON app.job FOR SELECT TO aiad_worker USING (true)")
    op.execute(
        "CREATE POLICY worker_update ON app.job FOR UPDATE TO aiad_worker "
        "USING (true) WITH CHECK (true)"
    )
    op.execute(
        f"CREATE POLICY worker_insert ON app.job FOR INSERT TO aiad_worker "
        f"WITH CHECK ({TENANT_MATCH})"
    )
    op.execute(
        f"CREATE POLICY worker_delete ON app.job FOR DELETE TO aiad_worker "
        f"USING (status IN ('done', 'failed') AND finished_at < now() - {RETENTION})"
    )
    # The scheduler needs the tenant list. A narrow function keeps app.tenant tenant-scoped
    # (same pattern as 0005); the registry holds configuration only.
    op.execute(_TENANTS_FN)
    op.execute("REVOKE ALL ON FUNCTION app.worker_tenants() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.worker_tenants() TO aiad_worker")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS app.worker_tenants()")
    op.execute("DROP TABLE IF EXISTS app.job")
