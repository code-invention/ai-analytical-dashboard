"""Encrypted source credentials per tenant and source, with RLS (REQ-002, REQ-070, ADR-009).

Revision ID: 0011
Revises: 0009
"""

from alembic import op

revision = "0011"
# The orchestrator sets this to "0010" after AIAD-128 PR-A merges.
down_revision = "0009"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0011 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"

_SQL = """
-- ciphertext = 12-byte nonce || AES-256-GCM output; the AAD is tenant_id:source.
CREATE TABLE app.connector_credential (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  ciphertext bytea NOT NULL CHECK (length(ciphertext) > 28),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source)
);
"""


def upgrade() -> None:
    op.execute(_SQL)
    op.execute("ALTER TABLE app.connector_credential ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.connector_credential FORCE ROW LEVEL SECURITY")
    # One policy per command, matching the grants; the worker only reads.
    using = f"USING ({TENANT_MATCH})"
    t = "app.connector_credential"
    op.execute(f"CREATE POLICY worker_select ON {t} FOR SELECT TO aiad_worker {using}")
    admin = f"({TENANT_MATCH} AND {ADMIN})"
    op.execute(f"CREATE POLICY admin_select ON {t} FOR SELECT TO aiad_app USING ({admin})")
    op.execute(f"CREATE POLICY admin_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({admin})")
    op.execute(
        f"CREATE POLICY admin_update ON {t} FOR UPDATE TO aiad_app "
        f"USING ({admin}) WITH CHECK ({admin})"
    )
    op.execute(f"REVOKE ALL ON {t} FROM aiad_app, aiad_worker")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {t} TO aiad_app")
    op.execute(f"GRANT SELECT ON {t} TO aiad_worker")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.connector_credential")
