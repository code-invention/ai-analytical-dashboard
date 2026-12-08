"""Admin function to link an unlinked source record to an AIAD registry record (AIAD-404, REQ-017).

A link from the Admin is a confirmed link, like a confirmed suggestion (0027). aiad_app has no
grant on the core tables, so the route calls a SECURITY DEFINER function. It takes the tenant from
app.tenant_id and needs the admin role. An advisory lock on the source record makes two Admins
who link it at the same time to two registry records end with one link and one -2.

Revision ID: 0042
Revises: 0041
"""

from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

_HEAD = "LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_REQUIRE_ADMIN = f"""IF {_TENANT} IS NULL OR ('admin' = ANY({_ROLE})) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;"""

# Returns 0 linked, -1 p_id is no registry record of this type, -2 source record linked already,
# -6 source record unknown (or a registry record).
_LINK = f"""
CREATE FUNCTION core.admin_link_registry_record(
  p_type text, p_id uuid, p_source text, p_source_id text)
RETURNS integer
{_HEAD}
AS $$
DECLARE
  v_tenant text := {_TENANT};
BEGIN
  {_REQUIRE_ADMIN}
  IF p_type NOT IN ('client', 'project') THEN
    RETURN -1;
  END IF;
  -- KEY SHARE makes a delete that starts after this point wait for this transaction. A delete
  -- already past its source_ref delete can still leave an orphan row; AIAD-417 fixes it.
  IF p_type = 'client' THEN
    PERFORM 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.id = p_id
      AND c.source = 'aiad' FOR KEY SHARE;
  ELSE
    PERFORM 1 FROM core.project p WHERE p.tenant_id = v_tenant AND p.id = p_id
      AND p.source = 'aiad' FOR KEY SHARE;
  END IF;
  IF NOT FOUND THEN
    RETURN -1;
  END IF;
  IF NOT (
    (p_type = 'client' AND (
      EXISTS (SELECT 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.source = p_source
              AND c.source_id = p_source_id AND c.source <> 'aiad')
      OR EXISTS (SELECT 1 FROM core.company o WHERE o.tenant_id = v_tenant
                 AND o.source = p_source AND o.source_id = p_source_id)))
    OR (p_type = 'project' AND EXISTS (
      SELECT 1 FROM core.project p WHERE p.tenant_id = v_tenant AND p.source = p_source
      AND p.source_id = p_source_id AND p.source <> 'aiad'))) THEN
    RETURN -6;
  END IF;
  -- The unique key of core.source_ref includes entity_id, so only this lock keeps it to one link.
  -- It covers only calls of this function; 0027 and 0030 can still race it (AIAD-417).
  PERFORM pg_advisory_xact_lock(
    hashtextextended(concat_ws('|', 'link', v_tenant, p_type, p_source, p_source_id), 0));
  IF EXISTS (SELECT 1 FROM core.source_ref r WHERE r.tenant_id = v_tenant
             AND r.entity_type = p_type AND r.source = p_source
             AND r.source_id = p_source_id) THEN
    RETURN -2;
  END IF;
  INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id)
    VALUES (v_tenant, p_source, p_source_id, p_type, p_id);
  UPDATE core.link_suggestion s
    SET status = CASE WHEN s.entity_id = p_id THEN 'accepted' ELSE 'rejected' END
    WHERE s.tenant_id = v_tenant AND s.entity_type = p_type AND s.source = p_source
      AND s.source_id = p_source_id AND s.status = 'pending';
  RETURN 0;
END
$$;
"""  # noqa: S608

_SIGNATURE = "core.admin_link_registry_record(text, uuid, text, text)"


def upgrade() -> None:
    op.execute(_LINK)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
