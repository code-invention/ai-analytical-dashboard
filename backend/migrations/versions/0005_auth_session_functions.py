"""SECURITY DEFINER functions for the login and the session lookup before a tenant is set.

Tech Lead decision 2026-11-17 (AIAD-122): no pre-login RLS policy; the lookup runs through a
narrow function. Both functions return only the columns the API needs, use a fixed search_path
and grant EXECUTE only to aiad_app. The tenant policies of 0002 stay strict.

Revision ID: 0005
Revises: 0003
(0004 is added by AIAD-118 on the same parent; the rebase that follows moves this to 0004.)
"""

from alembic import op

revision = "0005"
down_revision = "0003"
branch_labels = None
depends_on = None

# Runs as the function owner (aiad_owner, BYPASSRLS). OUT columns are prefixed to avoid clashes.
_LOOKUP = """
CREATE FUNCTION app.session_lookup(p_hash bytea)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  SELECT s.tenant_id, s.user_id, u.roles
  FROM app.web_session s
  JOIN app.user_account u ON u.tenant_id = s.tenant_id AND u.user_id = s.user_id
  WHERE s.session_hash = p_hash AND s.expires_at > now()
$$;
"""

# Roles come from the groups of this login (REQ-052). A user in several tenants gets the first
# tenant by name until the tenant switch exists (OQ-23).
_LOGIN = """
CREATE FUNCTION app.login_create_session(
  p_oid text, p_name text, p_email text, p_groups text[], p_hash bytea, p_expires timestamptz
)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text;
  v_roles text[];
  v_user uuid;
BEGIN
  SELECT min(m.tenant_id) INTO v_tenant
  FROM app.tenant_group_map m WHERE m.group_object_id = ANY (p_groups);
  IF v_tenant IS NULL THEN
    RETURN;
  END IF;
  SELECT array_agg(DISTINCT m.role ORDER BY m.role) INTO v_roles
  FROM app.tenant_group_map m
  WHERE m.tenant_id = v_tenant AND m.group_object_id = ANY (p_groups);
  INSERT INTO app.user_account AS u (tenant_id, entra_object_id, display_name, email, roles,
                                     last_login_at)
  VALUES (v_tenant, p_oid, p_name, p_email, v_roles, now())
  ON CONFLICT (tenant_id, entra_object_id) DO UPDATE
    SET display_name = EXCLUDED.display_name, email = EXCLUDED.email,
        roles = EXCLUDED.roles, last_login_at = now()
  RETURNING u.user_id INTO v_user;
  INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)
  VALUES (p_hash, v_tenant, v_user, p_expires);
  RETURN QUERY SELECT v_tenant, v_user, v_roles;
END
$$;
"""

_SIGNATURES = (
    "app.session_lookup(bytea)",
    "app.login_create_session(text, text, text, text[], bytea, timestamptz)",
)


def upgrade() -> None:
    op.execute(_LOOKUP)
    op.execute(_LOGIN)
    for signature in _SIGNATURES:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def downgrade() -> None:
    for signature in reversed(_SIGNATURES):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
