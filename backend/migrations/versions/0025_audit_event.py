"""Append-only audit log app.audit_event (REQ-055, REQ-082; ADR-003, ADR-006).

aiad_app gets SELECT and INSERT only. Nobody else changes rows: the retention job deletes through
app.purge_audit() (SECURITY DEFINER, owner aiad_owner, a later task).

Revision ID: 0025
Revises: 0024
"""

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0025 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
USER_ID = "NULLIF(current_setting('app.user_id', true), '')"

_TABLE_SQL = """
CREATE TABLE app.audit_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  user_id text NOT NULL CHECK (user_id <> ''),
  occurred_at timestamptz NOT NULL DEFAULT now(),
  request_id text CHECK (request_id <> ''),
  step_type text NOT NULL
    CHECK (step_type IN ('question', 'model_call', 'tool_call', 'sql', 'approval')),
  tool_name text CHECK (tool_name <> ''),
  input_summary text NOT NULL DEFAULT '' CHECK (length(input_summary) <= 2000),
  tokens_in integer NOT NULL DEFAULT 0 CHECK (tokens_in >= 0),
  tokens_out integer NOT NULL DEFAULT 0 CHECK (tokens_out >= 0),
  cost_usd numeric(14, 6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
  duration_ms integer NOT NULL DEFAULT 0 CHECK (duration_ms >= 0),
  status text NOT NULL CHECK (status IN ('ok', 'failed', 'stopped'))
);
-- Month-to-date usage per tenant (REQ-059, REQ-060) and the admin list (REQ-056).
CREATE INDEX audit_event_tenant_time_idx ON app.audit_event (tenant_id, occurred_at DESC);
-- The retention job finds old rows across tenants.
CREATE INDEX audit_event_time_idx ON app.audit_event (occurred_at);
"""


def upgrade() -> None:
    t = "app.audit_event"
    op.execute(_TABLE_SQL)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    # Migration 0001 grants aiad_app read and write on new tables: take UPDATE and DELETE back.
    op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute(f"GRANT SELECT, INSERT ON {t} TO aiad_app")
    op.execute(f"CREATE POLICY app_select ON {t} FOR SELECT TO aiad_app USING ({TENANT_MATCH})")
    # A user writes entries for their own tenant and their own name only.
    op.execute(
        f"CREATE POLICY app_insert ON {t} FOR INSERT TO aiad_app"
        f" WITH CHECK ({TENANT_MATCH} AND user_id = {USER_ID})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.audit_event")
