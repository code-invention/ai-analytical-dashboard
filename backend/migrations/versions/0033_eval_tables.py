"""Evaluation tables app.eval_case and app.eval_run, with RLS (REQ-041, REQ-072, REQ-080, ADR-013).

eval_case holds the management question set per tenant; its expected answers are real data, so
only Management of the tenant reads it from the API. eval_run keeps one row per case and run:
pass or fail, latency, tokens and cost. A CHECK keeps answer_text empty for the management set,
so stored results hold no real data. The evaluation CLI runs as aiad_worker (SELECT on cases,
INSERT on runs); only aiad_owner writes cases.

Revision ID: 0033
Revises: 0032
"""

from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0033 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
_ROLES = "string_to_array(current_setting('app.roles', true), ',')"
MANAGEMENT = f"{_ROLES} && ARRAY['management']"
MANAGEMENT_OR_ADMIN = f"{_ROLES} && ARRAY['management', 'admin']"

_SQL = """
CREATE TABLE app.eval_case (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  case_id text NOT NULL CHECK (case_id <> ''),
  kind text NOT NULL CHECK (kind IN ('number', 'text', 'injection')),
  question text NOT NULL CHECK (question <> ''),
  expected_number numeric,
  decimals integer NOT NULL DEFAULT 0 CHECK (decimals BETWEEN 0 AND 6),
  rubric text NOT NULL DEFAULT '',
  forbidden text[] NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, case_id),
  CHECK (kind <> 'number' OR expected_number IS NOT NULL)
);

CREATE TABLE app.eval_run (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id uuid NOT NULL,
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  set_name text NOT NULL CHECK (set_name IN ('synthetic', 'management')),
  case_id text NOT NULL CHECK (case_id <> ''),
  injection boolean NOT NULL DEFAULT false,
  passed boolean NOT NULL,
  latency_ms integer NOT NULL CHECK (latency_ms >= 0),
  input_tokens integer NOT NULL CHECK (input_tokens >= 0),
  output_tokens integer NOT NULL CHECK (output_tokens >= 0),
  cost_usd numeric(14, 6) NOT NULL CHECK (cost_usd >= 0),
  answer_text text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (set_name = 'synthetic' OR answer_text IS NULL)
);
CREATE INDEX eval_run_tenant_created_idx ON app.eval_run (tenant_id, created_at DESC);
CREATE INDEX eval_run_run_idx ON app.eval_run (run_id);
"""


def upgrade() -> None:
    op.execute(_SQL)
    for t in ("app.eval_case", "app.eval_run"):
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute("GRANT SELECT ON app.eval_case, app.eval_run TO aiad_app")
    op.execute("GRANT SELECT ON app.eval_case TO aiad_worker")
    op.execute("GRANT SELECT, INSERT ON app.eval_run TO aiad_worker")
    op.execute(
        f"CREATE POLICY app_select ON app.eval_case FOR SELECT TO aiad_app"
        f" USING ({TENANT_MATCH} AND {MANAGEMENT})"
    )
    op.execute(
        f"CREATE POLICY app_select ON app.eval_run FOR SELECT TO aiad_app"
        f" USING ({TENANT_MATCH} AND {MANAGEMENT_OR_ADMIN})"
    )
    op.execute(
        f"CREATE POLICY worker_select ON app.eval_case FOR SELECT TO aiad_worker"
        f" USING ({TENANT_MATCH})"
    )
    op.execute(
        f"CREATE POLICY worker_select ON app.eval_run FOR SELECT TO aiad_worker"
        f" USING ({TENANT_MATCH})"
    )
    op.execute(
        f"CREATE POLICY worker_insert ON app.eval_run FOR INSERT TO aiad_worker"
        f" WITH CHECK ({TENANT_MATCH})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.eval_run")
    op.execute("DROP TABLE IF EXISTS app.eval_case")
