"""Create a prebuilt dashboard for the session tenant from the worker (AIAD-377, REQ-094).

aiad_worker cannot insert the system owner into app.user_account. The function runs as its
owner, takes the tenant only from the session (never an argument), creates a dashboard only when
none with that title and owner exists, and shares it with every Management user of the tenant.
Only aiad_worker may execute it (REQ-052).

A second function counts the prebuilt dashboards of the session tenant for the Admin state
endpoint: row-level security hides every dashboard from an Admin, and the count shows no row.

Revision ID: 0041
Revises: 0040
"""

from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None

_SIGNATURE = "app.ensure_prebuilt_dashboard(text, jsonb)"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"

# `widgets` is an array of {"spec": object, "x": int, "y": int}. Returns true when it created one.
_FUNCTION = f"""
CREATE FUNCTION {_SIGNATURE.replace("(text, jsonb)", "(p_title text, p_widgets jsonb)")}
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := {_TENANT};
  v_owner uuid;
  v_dashboard uuid;
BEGIN
  IF v_tenant IS NULL OR ('worker' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role worker with a tenant required' USING ERRCODE = '42501';
  END IF;
  IF (p_title = ANY (ARRAY['Management Overview', 'Capacity and Delivery'])) IS NOT TRUE
     OR jsonb_typeof(p_widgets) IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'known title and widget array required' USING ERRCODE = '22023';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtext('prebuilt-dashboard:' || v_tenant || ':' || p_title));
  INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email, roles)
  VALUES (v_tenant, 'system:prebuilt-dashboards', 'Prebuilt dashboards',
    'prebuilt@system.invalid', '{{}}')
  ON CONFLICT (tenant_id, entra_object_id) DO UPDATE SET display_name = excluded.display_name
  RETURNING user_id INTO v_owner;
  IF EXISTS (SELECT 1 FROM app.dashboard d
             WHERE d.tenant_id = v_tenant AND d.owner_id = v_owner AND d.title = p_title) THEN
    RETURN false;
  END IF;
  INSERT INTO app.dashboard (tenant_id, owner_id, title)
  VALUES (v_tenant, v_owner, p_title) RETURNING id INTO v_dashboard;
  INSERT INTO app.widget (tenant_id, dashboard_id, spec, x, y)
  SELECT v_tenant, v_dashboard, w->'spec', (w->>'x')::int, (w->>'y')::int
  FROM jsonb_array_elements(p_widgets) AS w;
  INSERT INTO app.dashboard_share (tenant_id, dashboard_id, owner_id, user_id)
  SELECT v_tenant, v_dashboard, v_owner, u.user_id FROM app.user_account u
  WHERE u.tenant_id = v_tenant AND 'management' = ANY(u.roles);
  RETURN true;
END
$$;
"""  # noqa: S608

_COUNT = "app.prebuilt_dashboard_count()"
_COUNT_FUNCTION = f"""
CREATE FUNCTION {_COUNT} RETURNS integer
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
  IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  RETURN (SELECT count(*)::int FROM app.dashboard d
          JOIN app.user_account o ON o.tenant_id = d.tenant_id AND o.user_id = d.owner_id
          WHERE d.tenant_id = {_TENANT} AND o.entra_object_id = 'system:prebuilt-dashboards');
END
$$;
"""  # noqa: S608


def upgrade() -> None:
    op.execute(_FUNCTION)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_worker")
    op.execute(_COUNT_FUNCTION)
    op.execute(f"REVOKE ALL ON FUNCTION {_COUNT} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_COUNT} TO aiad_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_COUNT}")
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
