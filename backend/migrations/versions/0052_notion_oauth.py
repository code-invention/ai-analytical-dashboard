"""Notion OAuth storage: credential kind, state table, refresh write path (AIAD-384, REQ-096).

ADR-009, Amendment 2026-12-07. `kind` tells an API key from OAuth tokens without a decryption.
`app.oauth_state` holds the SHA-256 of each pending `state`, bound to a session and a tenant.
`app.store_refreshed_token` lets the worker and the API write a refreshed token pair, and
`app.purge_oauth_state` removes old states. Policy and function SQL is inline on purpose.

Revision ID: 0052
Revises: 0051
"""

from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

_STATE = "app.oauth_state"
_TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
_ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"
_ROLES = "string_to_array(current_setting('app.roles', true), ',')"
_STORE = "app.store_refreshed_token(text, bytea, bytea)"
_PURGE = "app.purge_oauth_state()"

_TABLE = """
CREATE TABLE app.oauth_state (
  state_hash bytea PRIMARY KEY CHECK (octet_length(state_hash) = 32),
  session_hash bytea NOT NULL REFERENCES app.web_session (session_hash) ON DELETE CASCADE,
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  source text NOT NULL CHECK (source <> ''),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX oauth_state_session_idx ON app.oauth_state (session_hash);
"""

_STORE_FN = f"""
CREATE FUNCTION app.store_refreshed_token(p_source text, p_old bytea, p_new bytea)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
  v_rows integer;
BEGIN
  IF v_tenant IS NULL
     OR (session_user <> 'aiad_worker'
         AND ('admin' = ANY({_ROLES}) OR 'management' = ANY({_ROLES})) IS NOT TRUE) THEN
    RAISE EXCEPTION 'not allowed' USING ERRCODE = '42501';
  END IF;
  IF p_source IS NULL OR p_source NOT IN ('notion') THEN
    RAISE EXCEPTION 'unknown source' USING ERRCODE = '22023';
  END IF;
  UPDATE app.connector_credential c SET ciphertext = p_new, updated_at = now()
    WHERE c.tenant_id = v_tenant AND c.source = p_source
      AND c.kind = 'oauth' AND c.ciphertext = p_old;
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows = 1;
END
$$;
"""  # noqa: S608

_PURGE_FN = """
CREATE FUNCTION app.purge_oauth_state()
RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_rows integer;
BEGIN
  DELETE FROM app.oauth_state WHERE created_at < now() - interval '10 minutes';
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows;
END
$$;
"""


def upgrade() -> None:
    op.execute(
        "ALTER TABLE app.connector_credential ADD COLUMN kind text NOT NULL DEFAULT 'api_key' "
        "CHECK (kind IN ('api_key', 'oauth'))"
    )
    op.execute(_TABLE)
    op.execute(f"ALTER TABLE {_STATE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {_STATE} FORCE ROW LEVEL SECURITY")
    admin = f"({_TENANT_MATCH} AND {_ADMIN})"
    op.execute(f"CREATE POLICY admin_select ON {_STATE} FOR SELECT TO aiad_app USING ({admin})")
    op.execute(
        f"CREATE POLICY admin_insert ON {_STATE} FOR INSERT TO aiad_app WITH CHECK ({admin})"
    )
    op.execute(f"CREATE POLICY admin_delete ON {_STATE} FOR DELETE TO aiad_app USING ({admin})")
    op.execute(f"REVOKE ALL ON {_STATE} FROM aiad_app, aiad_worker")
    op.execute(f"GRANT SELECT, INSERT, DELETE ON {_STATE} TO aiad_app")
    op.execute(_STORE_FN)
    op.execute(f"REVOKE ALL ON FUNCTION {_STORE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_STORE} TO aiad_worker, aiad_app")
    op.execute(_PURGE_FN)
    op.execute(f"REVOKE ALL ON FUNCTION {_PURGE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_PURGE} TO aiad_worker")


def downgrade() -> None:
    # OAuth ciphertext without `kind` would look like an API key; remove it before the column goes.
    op.execute("DELETE FROM app.connector_credential WHERE kind = 'oauth'")
    op.execute(f"DROP FUNCTION IF EXISTS {_PURGE}")
    op.execute(f"DROP FUNCTION IF EXISTS {_STORE}")
    op.execute(f"DROP TABLE IF EXISTS {_STATE}")
    op.execute("ALTER TABLE app.connector_credential DROP COLUMN IF EXISTS kind")
