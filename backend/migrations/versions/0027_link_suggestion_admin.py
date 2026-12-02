"""Admin functions for client and project link suggestions (AIAD-157, REQ-017, ADR-003).

aiad_app has no grant on the core tables, so the mapping screen reaches the suggestions through
two SECURITY DEFINER functions. Each takes the tenant from app.tenant_id and needs the admin role.
Confirming a suggestion writes the link to core.source_ref in the same transaction.

Revision ID: 0027
Revises: 0026
"""

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

_HEAD = "LANGUAGE plpgsql {volatility} SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
_REQUIRE_ADMIN = f"""IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;"""

# A client suggestion can name a HubSpot company; a project suggestion names a project.
_LIST = f"""
CREATE FUNCTION core.admin_list_link_suggestions()
RETURNS TABLE (out_id uuid, out_entity_type text, out_entity_id uuid, out_entity_name text,
               out_source text, out_source_id text, out_source_name text,
               out_confidence numeric, out_reason text)
{_HEAD.format(volatility="STABLE")}
AS $$
BEGIN
  {_REQUIRE_ADMIN}
  RETURN QUERY
    SELECT s.id, s.entity_type, s.entity_id,
           COALESCE(c.name, p.name, ''),
           s.source, s.source_id,
           COALESCE(sc.name, sco.name, sp.name, ''),
           s.confidence, s.reason
    FROM core.link_suggestion s
    LEFT JOIN core.client c ON s.entity_type = 'client'
      AND c.tenant_id = s.tenant_id AND c.id = s.entity_id
    LEFT JOIN core.project p ON s.entity_type = 'project'
      AND p.tenant_id = s.tenant_id AND p.id = s.entity_id
    LEFT JOIN core.client sc ON s.entity_type = 'client' AND sc.tenant_id = s.tenant_id
      AND sc.source = s.source AND sc.source_id = s.source_id
    LEFT JOIN core.company sco ON s.entity_type = 'client' AND sco.tenant_id = s.tenant_id
      AND sco.source = s.source AND sco.source_id = s.source_id
    LEFT JOIN core.project sp ON s.entity_type = 'project' AND sp.tenant_id = s.tenant_id
      AND sp.source = s.source AND sp.source_id = s.source_id
    WHERE s.tenant_id = {_TENANT} AND s.status = 'pending'
    ORDER BY s.confidence DESC, s.id;
END
$$;
"""  # noqa: S608

# Returns 0 when decided, -1 for an unknown suggestion, -2 when it was decided before.
_DECIDE = f"""
CREATE FUNCTION core.admin_decide_link_suggestion(p_id uuid, p_accept boolean)
RETURNS integer
{_HEAD.format(volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
  r core.link_suggestion;
BEGIN
  {_REQUIRE_ADMIN}
  UPDATE core.link_suggestion
    SET status = CASE WHEN p_accept THEN 'accepted' ELSE 'rejected' END
    WHERE tenant_id = v_tenant AND id = p_id AND status = 'pending'
    RETURNING * INTO r;
  IF NOT FOUND THEN
    RETURN CASE WHEN EXISTS (SELECT 1 FROM core.link_suggestion
                             WHERE tenant_id = v_tenant AND id = p_id) THEN -2 ELSE -1 END;
  END IF;
  IF p_accept THEN
    INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id)
      VALUES (v_tenant, r.source, r.source_id, r.entity_type, r.entity_id)
      ON CONFLICT DO NOTHING;
  END IF;
  RETURN 0;
END
$$;
"""  # noqa: S608

_GRANTS = (
    "core.admin_list_link_suggestions()",
    "core.admin_decide_link_suggestion(uuid, boolean)",
)


def upgrade() -> None:
    op.execute(_LIST)
    op.execute(_DECIDE)
    for signature in _GRANTS:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def downgrade() -> None:
    for signature in reversed(_GRANTS):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
