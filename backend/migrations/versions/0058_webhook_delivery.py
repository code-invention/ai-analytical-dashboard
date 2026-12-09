"""Verified webhooks: tenant key, sealed secrets, replay store, purge (AIAD-200, REQ-014).

`app.tenant.webhook_key` is the opaque path segment of `/api/webhooks/{source}/{tenantKey}`: 122
random bits per tenant, unique, not a secret. `app.webhook_secret` holds the sealed per-tenant
signing secret (AES-256-GCM, ADR-009); no app role can read or write it, only the owner CLI
writes and only `app.webhook_lookup` reads. The public route has no session, so the lookup is a
SECURITY DEFINER function that aiad_app may call. `app.webhook_delivery` is the replay store:
aiad_app may only INSERT, in the tenant that the verified lookup returned. The purge function
deletes entries after 24 hours and is callable by aiad_worker only. SQL is inline on purpose.

Revision ID: 0058
Revises: 0057
"""

from alembic import op

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None

_TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
_LOOKUP = "app.webhook_lookup(text, text)"
_PURGE = "app.purge_webhook_delivery()"

_TABLES = """
ALTER TABLE app.tenant ADD COLUMN webhook_key text NOT NULL
  DEFAULT replace(gen_random_uuid()::text, '-', '');
ALTER TABLE app.tenant ADD CONSTRAINT tenant_webhook_key_key UNIQUE (webhook_key);
ALTER TABLE app.tenant ADD CONSTRAINT tenant_webhook_key_shape
  CHECK (webhook_key ~ '^[0-9a-f]{32}$');

CREATE TABLE app.webhook_secret (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source IN ('jira', 'hubspot')),
  ciphertext bytea NOT NULL CHECK (length(ciphertext) > 28),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source)
);

CREATE TABLE app.webhook_delivery (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source IN ('jira', 'hubspot')),
  delivery_id text NOT NULL CHECK (delivery_id ~ '^[A-Za-z0-9._:-]{1,128}$'),
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, source, delivery_id)
);
CREATE INDEX webhook_delivery_received_idx ON app.webhook_delivery (received_at);
"""

_LOOKUP_FN = """
CREATE FUNCTION app.webhook_lookup(p_source text, p_tenant_key text)
RETURNS TABLE (tenant_id text, ciphertext bytea)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  SELECT t.tenant_id, s.ciphertext
    FROM app.tenant t
    LEFT JOIN app.webhook_secret s ON s.tenant_id = t.tenant_id AND s.source = p_source
   WHERE t.webhook_key = p_tenant_key
$$;
"""

_PURGE_FN = """
CREATE FUNCTION app.purge_webhook_delivery()
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_rows integer;
BEGIN
  DELETE FROM app.webhook_delivery WHERE received_at < now() - interval '24 hours';
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows;
END
$$;
"""


def upgrade() -> None:
    op.execute(_TABLES)
    for table in ("webhook_secret", "webhook_delivery"):
        op.execute(f"ALTER TABLE app.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE app.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON app.{table} FROM aiad_app, aiad_worker")
    # No grant on the secret table: the policy only keeps the isolation rules uniform.
    op.execute(
        f"CREATE POLICY tenant_read ON app.webhook_secret FOR SELECT TO aiad_app "
        f"USING ({_TENANT_MATCH})"
    )
    op.execute("GRANT INSERT ON app.webhook_delivery TO aiad_app")
    op.execute(
        f"CREATE POLICY tenant_insert ON app.webhook_delivery FOR INSERT TO aiad_app "
        f"WITH CHECK ({_TENANT_MATCH})"
    )
    op.execute(_LOOKUP_FN)
    op.execute(f"REVOKE ALL ON FUNCTION {_LOOKUP} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_LOOKUP} TO aiad_app")
    op.execute(_PURGE_FN)
    op.execute(f"REVOKE ALL ON FUNCTION {_PURGE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_PURGE} TO aiad_worker")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_PURGE}")
    op.execute(f"DROP FUNCTION IF EXISTS {_LOOKUP}")
    op.execute("DROP TABLE IF EXISTS app.webhook_delivery")
    op.execute("DROP TABLE IF EXISTS app.webhook_secret")
    op.execute("ALTER TABLE app.tenant DROP COLUMN IF EXISTS webhook_key")
