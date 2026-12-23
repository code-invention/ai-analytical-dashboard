"""The dashboard of each connected app (AIAD-535, REQ-094).

`app.ensure_prebuilt_dashboard` creates a dashboard only for a title in its list. The list gets
the titles of the five app dashboards. It loses the title 'Capacity and Delivery': migration 0060
removed that dashboard, so the function must not create it again. The rest of the function is
the one of migration 0041.

`app.prebuilt_dashboard_count` counted each dashboard of the system owner. The Admin state of
the standard dashboards reads it, so an app dashboard alone made the state "created". The
function now counts the Management Overview only.

The chat role loses SELECT on the two absence views of migration 0070 (review of PR #457). The
parser check of the chat tools was the only control between the model and the absence days of
each person. The database now refuses `aiad_ai` too. Widgets and the drill-down run as
`aiad_app`, so they keep their access.

Revision ID: 0071
Revises: 0070
"""

from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None

_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
_OLD_TITLES = "'Management Overview', 'Capacity and Delivery'"
_TITLES = "'Management Overview', 'MOCO', 'Notion', 'Jira', 'HubSpot', 'Asana'"
_REVOKE = "REVOKE SELECT ON curated.v_absence_day, curated.v_absence_daily FROM aiad_ai"
_GRANT = "GRANT SELECT ON curated.v_absence_day, curated.v_absence_daily TO aiad_ai"


def _absence_grant(statement: str) -> None:
    # The owner of the views gave the grant (default privileges of 0001), so the owner changes it.
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(statement)
    op.execute("RESET ROLE")


def _ensure(titles: str) -> str:
    return f"""
CREATE OR REPLACE FUNCTION app.ensure_prebuilt_dashboard(p_title text, p_widgets jsonb)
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
  IF (p_title = ANY (ARRAY[{titles}])) IS NOT TRUE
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


def _count(only: str) -> str:
    return f"""
CREATE OR REPLACE FUNCTION app.prebuilt_dashboard_count() RETURNS integer
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
  IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  RETURN (SELECT count(*)::int FROM app.dashboard d
          JOIN app.user_account o ON o.tenant_id = d.tenant_id AND o.user_id = d.owner_id
          WHERE d.tenant_id = {_TENANT} AND o.entra_object_id = 'system:prebuilt-dashboards'{only});
END
$$;
"""  # noqa: S608


def upgrade() -> None:
    # CREATE OR REPLACE keeps the owner and the grants of migration 0041.
    op.execute(_ensure(_TITLES))
    op.execute(_count(" AND d.title = 'Management Overview'"))
    _absence_grant(_REVOKE)


def downgrade() -> None:
    op.execute(_ensure(_OLD_TITLES))
    op.execute(_count(""))
    _absence_grant(_GRANT)
