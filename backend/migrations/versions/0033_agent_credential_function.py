"""Narrow credential path for the agent's live lookups (AIAD-304, REQ-039, REQ-070, ADR-003).

app.connector_credential is readable by aiad_app only with the admin role. A Management chat user
is no admin, so the agent reads one credential through a SECURITY DEFINER function instead. The
function takes the tenant from app.tenant_id, needs the management role, accepts one of four
sources and returns the ciphertext of that one row. It adds no grant on the table and no policy.

Revision ID: 0033
Revises: 0032
"""

from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

_SIGNATURE = "app.agent_source_credential(text)"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"

# Runs as the owner (aiad_owner, BYPASSRLS), so the WHERE clause is the only tenant filter.
_FUNCTION = f"""
CREATE FUNCTION app.agent_source_credential(p_source text)
RETURNS bytea
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := {_TENANT};
  v_blob bytea;
BEGIN
  IF v_tenant IS NULL OR ('management' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role management required' USING ERRCODE = '42501';
  END IF;
  IF p_source IS NULL OR p_source NOT IN ('jira', 'notion', 'moco', 'hubspot') THEN
    RAISE EXCEPTION 'unknown source' USING ERRCODE = '22023';
  END IF;
  SELECT c.ciphertext INTO v_blob FROM app.connector_credential c
    WHERE c.tenant_id = v_tenant AND c.source = p_source;
  RETURN v_blob;
END
$$;
"""  # noqa: S608


def upgrade() -> None:
    op.execute(_FUNCTION)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
