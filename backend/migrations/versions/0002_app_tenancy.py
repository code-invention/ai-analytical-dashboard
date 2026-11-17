"""Tenant registry, group map, user accounts and web sessions with RLS (architecture 3.1, 3.2).

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("tenant", "tenant_group_map", "user_account", "web_session")
# '' after a transaction with local settings ends on a pooled connection; NULLIF makes it NULL.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"

_TABLES_SQL = """
CREATE TABLE app.tenant (
  tenant_id text PRIMARY KEY CHECK (tenant_id <> ''),
  display_name text NOT NULL,
  status text NOT NULL CHECK (status IN ('onboarding', 'live')),
  is_eval boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Written only by the aiad_owner CLI (ADR-004); aiad_app reads it.
CREATE TABLE app.tenant_group_map (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  group_object_id text NOT NULL CHECK (group_object_id <> ''),
  role text NOT NULL CHECK (role IN ('management', 'admin')),
  PRIMARY KEY (tenant_id, group_object_id, role)
);

CREATE TABLE app.user_account (
  user_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  entra_object_id text NOT NULL CHECK (entra_object_id <> ''),
  display_name text NOT NULL,
  email text NOT NULL,
  roles text[] NOT NULL CHECK (roles <@ ARRAY['management', 'admin']),
  created_at timestamptz NOT NULL DEFAULT now(),
  last_login_at timestamptz,
  UNIQUE (tenant_id, entra_object_id),
  UNIQUE (tenant_id, user_id)
);

-- Only the SHA-256 of the session ID is stored (ADR-004, OWASP A02).
CREATE TABLE app.web_session (
  session_hash bytea PRIMARY KEY CHECK (octet_length(session_hash) = 32),
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  user_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  FOREIGN KEY (tenant_id, user_id) REFERENCES app.user_account (tenant_id, user_id)
    ON DELETE CASCADE
);
CREATE INDEX web_session_expires_at_idx ON app.web_session (expires_at);
"""

# Registry rows are configuration, not source data (REQ-085).
_SEED_SQL = """
INSERT INTO app.tenant (tenant_id, display_name, status, is_eval) VALUES
  ('code-invention', 'Code Invention', 'live', false),
  ('ew-tec', 'EW-Tec', 'onboarding', false),
  ('futurebrains', 'futurebrains', 'onboarding', false),
  ('eval', 'Evaluation (synthetic)', 'live', true)
ON CONFLICT (tenant_id) DO NOTHING;
"""


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        op.execute(f"ALTER TABLE app.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE app.{table} FORCE ROW LEVEL SECURITY")
    # Registry and group map are read-only for the API; default privileges gave it write access.
    for table in ("tenant", "tenant_group_map"):
        op.execute(f"REVOKE ALL ON app.{table} FROM aiad_app")
        op.execute(f"GRANT SELECT ON app.{table} TO aiad_app")
        op.execute(
            f"CREATE POLICY tenant_read ON app.{table} FOR SELECT TO aiad_app "
            f"USING ({TENANT_MATCH})"
        )
    for table in ("user_account", "web_session"):
        op.execute(
            f"CREATE POLICY tenant_rw ON app.{table} FOR ALL TO aiad_app "
            f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"
        )
    op.execute(_SEED_SQL)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS app.{table}")
