"""Admin record counts per source and entity for the Data sources page (AIAD-201, REQ-088).

aiad_app has no grant on core or raw, and row-level security hides business rows from an Admin.
The function counts rows of raw.record for the tenant of the session. It takes no tenant
argument, needs the admin role and returns counts only (REQ-053).

Revision ID: 0040
Revises: 0039
"""

from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None

_SIGNATURE = "core.admin_source_counts()"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"

_FUNCTION = f"""
CREATE FUNCTION {_SIGNATURE}
RETURNS TABLE (out_source text, out_entity text, out_n bigint)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
  IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  RETURN QUERY
    SELECT r.source, r.entity, count(*)
    FROM raw.record r
    WHERE r.tenant_id = {_TENANT}
    GROUP BY r.source, r.entity
    ORDER BY r.source, r.entity;
END
$$;
"""  # noqa: S608


def upgrade() -> None:
    op.execute(_FUNCTION)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
