"""Share the standard dashboards with a Management user at sign-in (AIAD-386, REQ-094, REQ-052).

The function takes the tenant, the user and the roles only from the session context, never from
an argument. Without a tenant, a user or the management role it shares nothing and returns 0, so
the sign-in does not fail. It shares only with the session user and adds no second share.
Only aiad_app may execute it.

Revision ID: 0047
Revises: 0046
"""

from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

_SIGNATURE = "app.share_prebuilt_dashboards()"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
_USER = "NULLIF(current_setting('app.user_id', true), '')"

_FUNCTION = f"""
CREATE FUNCTION {_SIGNATURE} RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := {_TENANT};
  v_user uuid;
  v_count integer;
BEGIN
  IF v_tenant IS NULL OR {_USER} IS NULL OR ('management' = ANY({_ROLE})) IS NOT TRUE THEN
    RETURN 0;
  END IF;
  v_user := {_USER}::uuid;
  INSERT INTO app.dashboard_share (tenant_id, dashboard_id, owner_id, user_id)
  SELECT d.tenant_id, d.id, d.owner_id, u.user_id
  FROM app.dashboard d
  JOIN app.user_account o ON o.tenant_id = d.tenant_id AND o.user_id = d.owner_id
  JOIN app.user_account u ON u.tenant_id = d.tenant_id AND u.user_id = v_user
    AND 'management' = ANY(u.roles)
  WHERE d.tenant_id = v_tenant AND o.entra_object_id = 'system:prebuilt-dashboards'
    AND d.owner_id <> v_user
  ON CONFLICT DO NOTHING;
  GET DIAGNOSTICS v_count = ROW_COUNT;
  RETURN v_count;
END
$$;
"""  # noqa: S608


def upgrade() -> None:
    op.execute(_FUNCTION)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
