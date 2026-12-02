"""Admin functions for AIAD registry clients and projects (AIAD-291, REQ-017, ADR-003).

aiad_app has no grant on the core tables, so the mapping screen creates, renames and deletes
registry records (source = 'aiad') through SECURITY DEFINER functions. Each takes the tenant from
app.tenant_id and needs the admin role. A partial unique index keeps registry names unique per
type and tenant, ignoring case.

Revision ID: 0030
Revises: 0029
"""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

_HEAD = "LANGUAGE plpgsql {volatility} SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
_REQUIRE_ADMIN = f"""IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;"""
# True when the AIAD record of that type and id exists in the tenant.
_IS_REGISTRY = """(
    EXISTS (SELECT 1 FROM core.client c WHERE p_type = 'client' AND c.tenant_id = v_tenant
            AND c.id = p_id AND c.source = 'aiad')
    OR EXISTS (SELECT 1 FROM core.project p WHERE p_type = 'project' AND p.tenant_id = v_tenant
               AND p.id = p_id AND p.source = 'aiad'))"""

_INDEXES = (
    "CREATE UNIQUE INDEX client_aiad_name_key ON core.client (tenant_id, lower(name))"
    " WHERE source = 'aiad'",
    "CREATE UNIQUE INDEX project_aiad_name_key ON core.project (tenant_id, lower(name))"
    " WHERE source = 'aiad'",
)

# One row per confirmed link; a record without links has one row with null source columns.
_LIST = f"""
CREATE FUNCTION core.admin_list_registry(p_type text)
RETURNS TABLE (out_id uuid, out_name text, out_client_id uuid,
               out_source text, out_source_id text, out_source_name text)
{_HEAD.format(volatility="STABLE")}
AS $$
BEGIN
  {_REQUIRE_ADMIN}
  IF p_type = 'client' THEN
    RETURN QUERY
      SELECT c.id, c.name, NULL::uuid, r.source, r.source_id, COALESCE(sc.name, sco.name, '')
      FROM core.client c
      LEFT JOIN core.source_ref r ON r.tenant_id = c.tenant_id
        AND r.entity_type = 'client' AND r.entity_id = c.id
      LEFT JOIN core.client sc ON sc.tenant_id = r.tenant_id
        AND sc.source = r.source AND sc.source_id = r.source_id
      LEFT JOIN core.company sco ON sco.tenant_id = r.tenant_id
        AND sco.source = r.source AND sco.source_id = r.source_id
      WHERE c.tenant_id = {_TENANT} AND c.source = 'aiad'
      ORDER BY lower(c.name), c.id, r.source, r.source_id;
  ELSE
    RETURN QUERY
      SELECT p.id, p.name, p.client_id, r.source, r.source_id, COALESCE(sp.name, '')
      FROM core.project p
      LEFT JOIN core.source_ref r ON r.tenant_id = p.tenant_id
        AND r.entity_type = 'project' AND r.entity_id = p.id
      LEFT JOIN core.project sp ON sp.tenant_id = r.tenant_id
        AND sp.source = r.source AND sp.source_id = r.source_id
      WHERE p.tenant_id = {_TENANT} AND p.source = 'aiad'
      ORDER BY lower(p.name), p.id, r.source, r.source_id;
  END IF;
END
$$;
"""  # noqa: S608

_UNLINKED = f"""
CREATE FUNCTION core.admin_list_unlinked_records(p_type text)
RETURNS TABLE (out_source text, out_source_id text, out_name text)
{_HEAD.format(volatility="STABLE")}
AS $$
BEGIN
  {_REQUIRE_ADMIN}
  RETURN QUERY
    SELECT s.source, s.source_id, s.name
    FROM (
      SELECT c.tenant_id, c.source, c.source_id, c.name FROM core.client c
        WHERE p_type = 'client' AND c.source <> 'aiad'
      UNION ALL
      SELECT o.tenant_id, o.source, o.source_id, o.name FROM core.company o
        WHERE p_type = 'client'
      UNION ALL
      SELECT p.tenant_id, p.source, p.source_id, p.name FROM core.project p
        WHERE p_type = 'project' AND p.source <> 'aiad'
    ) s
    WHERE s.tenant_id = {_TENANT}
      AND NOT EXISTS (SELECT 1 FROM core.source_ref r
                      WHERE r.tenant_id = s.tenant_id AND r.entity_type = p_type
                        AND r.source = s.source AND r.source_id = s.source_id)
    ORDER BY lower(s.name), s.source, s.source_id;
END
$$;
"""  # noqa: S608

# out_code: 0 created, -1 source record missing, -2 already linked, -3 name taken,
# -4 client is not an AIAD client, -5 empty name.
_CREATE = f"""
CREATE FUNCTION core.admin_create_registry_record(
  p_type text, p_name text, p_source text, p_source_id text, p_client_id uuid)
RETURNS TABLE (out_code integer, out_id uuid, out_name text, out_source_name text)
{_HEAD.format(volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
  v_name text := btrim(p_name);
  v_source_name text;
  v_id uuid := gen_random_uuid();
BEGIN
  {_REQUIRE_ADMIN}
  IF p_source IS NOT NULL THEN
    IF p_type = 'client' THEN
      SELECT s.name INTO v_name FROM (
        SELECT c.name FROM core.client c WHERE c.tenant_id = v_tenant
          AND c.source = p_source AND c.source_id = p_source_id AND c.source <> 'aiad'
        UNION ALL
        SELECT o.name FROM core.company o WHERE o.tenant_id = v_tenant
          AND o.source = p_source AND o.source_id = p_source_id
      ) s LIMIT 1;
    ELSE
      SELECT p.name INTO v_name FROM core.project p WHERE p.tenant_id = v_tenant
        AND p.source = p_source AND p.source_id = p_source_id AND p.source <> 'aiad';
    END IF;
    IF NOT FOUND THEN
      RETURN QUERY SELECT -1, NULL::uuid, NULL::text, NULL::text;
      RETURN;
    END IF;
    IF EXISTS (SELECT 1 FROM core.source_ref r WHERE r.tenant_id = v_tenant
               AND r.entity_type = p_type AND r.source = p_source
               AND r.source_id = p_source_id) THEN
      RETURN QUERY SELECT -2, NULL::uuid, NULL::text, NULL::text;
      RETURN;
    END IF;
    v_source_name := v_name;
    v_name := left(btrim(v_name), 200);
  END IF;
  IF v_name IS NULL OR v_name = '' THEN
    RETURN QUERY SELECT -5, NULL::uuid, NULL::text, NULL::text;
    RETURN;
  END IF;
  IF p_client_id IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.id = p_client_id
       AND c.source = 'aiad') THEN
    RETURN QUERY SELECT -4, NULL::uuid, NULL::text, NULL::text;
    RETURN;
  END IF;
  BEGIN
    IF p_type = 'client' THEN
      INSERT INTO core.client (id, tenant_id, source, source_id, name)
        VALUES (v_id, v_tenant, 'aiad', v_id::text, v_name);
    ELSE
      INSERT INTO core.project (id, tenant_id, source, source_id, name, client_id)
        VALUES (v_id, v_tenant, 'aiad', v_id::text, v_name, p_client_id);
    END IF;
  EXCEPTION WHEN unique_violation THEN
    RETURN QUERY SELECT -3, NULL::uuid, NULL::text, NULL::text;
    RETURN;
  END;
  IF p_source IS NOT NULL THEN
    INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id)
      VALUES (v_tenant, p_source, p_source_id, p_type, v_id);
    DELETE FROM core.link_suggestion s WHERE s.tenant_id = v_tenant AND s.entity_type = p_type
      AND s.source = p_source AND s.source_id = p_source_id AND s.status = 'pending';
  END IF;
  RETURN QUERY SELECT 0, v_id, v_name, v_source_name;
END
$$;
"""  # noqa: S608

# p_name null keeps the name; p_set_client false keeps the client (null p_client_id clears it).
# Returns 0, -1 unknown or not an AIAD record, -3 name taken, -4 bad client.
_UPDATE = f"""
CREATE FUNCTION core.admin_update_registry_record(
  p_type text, p_id uuid, p_name text, p_set_client boolean, p_client_id uuid)
RETURNS integer
{_HEAD.format(volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
BEGIN
  {_REQUIRE_ADMIN}
  IF NOT {_IS_REGISTRY} THEN
    RETURN -1;
  END IF;
  IF p_type = 'project' AND p_set_client AND p_client_id IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.id = p_client_id
       AND c.source = 'aiad') THEN
    RETURN -4;
  END IF;
  BEGIN
    IF p_type = 'client' THEN
      UPDATE core.client SET name = COALESCE(btrim(p_name), name)
        WHERE tenant_id = v_tenant AND id = p_id;
    ELSE
      UPDATE core.project SET name = COALESCE(btrim(p_name), name),
          client_id = CASE WHEN p_set_client THEN p_client_id ELSE client_id END
        WHERE tenant_id = v_tenant AND id = p_id;
    END IF;
  EXCEPTION WHEN unique_violation THEN
    RETURN -3;
  END;
  RETURN 0;
END
$$;
"""  # noqa: S608

# Returns 0, or -1 for an unknown record or one that is not an AIAD record.
_DELETE = f"""
CREATE FUNCTION core.admin_delete_registry_record(p_type text, p_id uuid)
RETURNS integer
{_HEAD.format(volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
BEGIN
  {_REQUIRE_ADMIN}
  IF NOT {_IS_REGISTRY} THEN
    RETURN -1;
  END IF;
  DELETE FROM core.source_ref WHERE tenant_id = v_tenant AND entity_type = p_type
    AND entity_id = p_id;
  DELETE FROM core.link_suggestion WHERE tenant_id = v_tenant AND entity_type = p_type
    AND entity_id = p_id;
  IF p_type = 'client' THEN
    UPDATE core.project SET client_id = NULL WHERE tenant_id = v_tenant AND client_id = p_id;
    DELETE FROM core.client WHERE tenant_id = v_tenant AND id = p_id;
  ELSE
    DELETE FROM core.project WHERE tenant_id = v_tenant AND id = p_id;
  END IF;
  RETURN 0;
END
$$;
"""  # noqa: S608

_GRANTS = (
    "core.admin_list_registry(text)",
    "core.admin_list_unlinked_records(text)",
    "core.admin_create_registry_record(text, text, text, text, uuid)",
    "core.admin_update_registry_record(text, uuid, text, boolean, uuid)",
    "core.admin_delete_registry_record(text, uuid)",
)


def upgrade() -> None:
    for index in _INDEXES:
        op.execute(index)
    for function in (_LIST, _UNLINKED, _CREATE, _UPDATE, _DELETE):
        op.execute(function)
    for signature in _GRANTS:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def downgrade() -> None:
    for signature in reversed(_GRANTS):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
    op.execute("DROP INDEX IF EXISTS core.project_aiad_name_key")
    op.execute("DROP INDEX IF EXISTS core.client_aiad_name_key")
