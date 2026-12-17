"""Allow Asana, Jira and HubSpot in the refresh write path (AIAD-491, REQ-097, REQ-099, REQ-066).

ADR-009, Amendment 2026-12-17, item 7. `app.store_refreshed_token` accepted `notion` only
(migration 0052). The allow-list now has `notion`, `asana`, `jira` and `hubspot`. The body is the
body of 0052; only the allow-list changes. SQL is inline on purpose: a later code change must
not alter what 0062 does. Downgrade restores the `notion`-only function.

Revision ID: 0062
Revises: 0061
"""

from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None

_STORE = "app.store_refreshed_token(text, bytea, bytea)"
_ROLES = "string_to_array(current_setting('app.roles', true), ',')"


def _store_fn(sources: str) -> str:
    return f"""
CREATE OR REPLACE FUNCTION app.store_refreshed_token(p_source text, p_old bytea, p_new bytea)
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
  IF p_source IS NULL OR p_source NOT IN ({sources}) THEN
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


def _apply(sources: str) -> None:
    op.execute(_store_fn(sources))
    op.execute(f"REVOKE ALL ON FUNCTION {_STORE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_STORE} TO aiad_worker, aiad_app")


def upgrade() -> None:
    _apply("'notion', 'asana', 'jira', 'hubspot'")


def downgrade() -> None:
    _apply("'notion'")
