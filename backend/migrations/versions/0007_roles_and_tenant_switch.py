"""Roles for every mapped tenant at login, the /api/me read and the tenant switch (AIAD-124).

Same rules as 0005: SECURITY DEFINER, fixed search_path, EXECUTE only for aiad_app. A user gets
one user_account per tenant the groups map to; a tenant that the groups no longer map to loses
its roles at the next login (REQ-052).

Revision ID: 0007
Revises: 0006
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_LOGIN = """
CREATE OR REPLACE FUNCTION app.login_create_session(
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
  -- A tenant dropped from the groups loses its roles and its sessions (REQ-052).
  WITH cleared AS (
    UPDATE app.user_account u SET roles = '{}'
    WHERE u.entra_object_id = p_oid AND u.roles <> '{}'
      AND NOT EXISTS (SELECT 1 FROM app.tenant_group_map m
                      WHERE m.tenant_id = u.tenant_id AND m.group_object_id = ANY (p_groups))
    RETURNING u.tenant_id, u.user_id
  )
  DELETE FROM app.web_session s USING cleared c
  WHERE s.tenant_id = c.tenant_id AND s.user_id = c.user_id;
  INSERT INTO app.user_account AS u (tenant_id, entra_object_id, display_name, email, roles,
                                     last_login_at)
  SELECT m.tenant_id, p_oid, p_name, p_email,
         array_agg(DISTINCT m.role ORDER BY m.role), now()
  FROM app.tenant_group_map m WHERE m.group_object_id = ANY (p_groups)
  GROUP BY m.tenant_id
  ON CONFLICT (tenant_id, entra_object_id) DO UPDATE
    SET display_name = EXCLUDED.display_name, email = EXCLUDED.email,
        roles = EXCLUDED.roles, last_login_at = now();
  -- The first tenant by name starts the session; the user switches later (OQ-23).
  SELECT u.tenant_id, u.user_id, u.roles INTO v_tenant, v_user, v_roles
  FROM app.user_account u
  WHERE u.entra_object_id = p_oid AND u.roles <> '{}'
  ORDER BY u.tenant_id LIMIT 1;
  IF v_tenant IS NULL THEN
    RETURN;
  END IF;
  INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)
  VALUES (p_hash, v_tenant, v_user, p_expires);
  RETURN QUERY SELECT v_tenant, v_user, v_roles;
END
$$;
"""

# 0006 lookup plus `u.roles <> '{}'`: a tenant whose roles were cleared at login is closed.
_LOOKUP = """
CREATE OR REPLACE FUNCTION app.session_lookup(p_hash bytea, p_now timestamptz, p_idle_minutes int)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  WITH touched AS (
    UPDATE app.web_session s SET last_seen_at = p_now
    WHERE s.session_hash = p_hash
      AND s.expires_at > p_now
      AND s.last_seen_at > p_now - make_interval(mins => p_idle_minutes)
    RETURNING s.tenant_id, s.user_id
  )
  SELECT t.tenant_id, t.user_id, u.roles
  FROM touched t
  JOIN app.user_account u ON u.tenant_id = t.tenant_id AND u.user_id = t.user_id
                         AND u.roles <> '{}'
$$;
"""

_ME = """
CREATE FUNCTION app.session_me(p_hash bytea)
RETURNS TABLE (out_user_id uuid, out_name text, out_email text, out_active_tenant text,
               out_tenant_id text, out_tenant_name text, out_roles text[])
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
  SELECT s.user_id, cur.display_name, cur.email, s.tenant_id,
         u.tenant_id, t.display_name, u.roles
  FROM app.web_session s
  JOIN app.user_account cur ON cur.tenant_id = s.tenant_id AND cur.user_id = s.user_id
                           AND cur.roles <> '{}'
  JOIN app.user_account u ON u.entra_object_id = cur.entra_object_id AND u.roles <> '{}'
  JOIN app.tenant t ON t.tenant_id = u.tenant_id
  WHERE s.session_hash = p_hash AND s.expires_at > now()
  ORDER BY u.tenant_id
$$;
"""

# The new session keeps the old expiry: a switch never extends the absolute lifetime.
_SWITCH = """
CREATE FUNCTION app.switch_tenant(p_old bytea, p_new bytea, p_tenant text)
RETURNS TABLE (out_tenant_id text, out_user_id uuid, out_roles text[])
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_expires timestamptz;
  v_user uuid;
  v_roles text[];
BEGIN
  SELECT t.user_id, t.roles, s.expires_at INTO v_user, v_roles, v_expires
  FROM app.web_session s
  JOIN app.user_account cur ON cur.tenant_id = s.tenant_id AND cur.user_id = s.user_id
  JOIN app.user_account t ON t.entra_object_id = cur.entra_object_id
                         AND t.tenant_id = p_tenant AND t.roles <> '{}'
  WHERE s.session_hash = p_old AND s.expires_at > now()
  FOR UPDATE OF s;
  IF v_user IS NULL THEN
    RETURN;
  END IF;
  -- Two switches with one cookie: the second DELETE waits, finds no row and returns nothing.
  DELETE FROM app.web_session WHERE session_hash = p_old AND expires_at > now();
  IF NOT FOUND THEN
    RETURN;
  END IF;
  INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)
  VALUES (p_new, p_tenant, v_user, v_expires);
  RETURN QUERY SELECT p_tenant, v_user, v_roles;
END
$$;
"""

_SIGNATURES = (
    "app.session_me(bytea)",
    "app.switch_tenant(bytea, bytea, text)",
)


def upgrade() -> None:
    op.execute(_LOGIN)
    op.execute(_LOOKUP)
    op.execute(_ME)
    op.execute(_SWITCH)
    for signature in _SIGNATURES:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def _body(file: str, name: str) -> str:
    path = Path(__file__).with_name(file)
    spec = spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None  # noqa: S101
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return str(getattr(module, name))


def downgrade() -> None:
    for signature in reversed(_SIGNATURES):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
    # Back to the 0006 lookup and the 0005 login.
    for file, name in (
        ("0006_session_idle_and_logout.py", "_LOOKUP"),
        ("0005_auth_session_functions.py", "_LOGIN"),
    ):
        op.execute(_body(file, name).replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION"))
