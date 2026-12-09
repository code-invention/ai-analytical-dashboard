"""Close the registry link races: double link, orphan link, deadlock (AIAD-417, REQ-017).

Lock order of every function that links or deletes a registry record:
  1. the registry row (link and accept: FOR KEY SHARE; delete: FOR UPDATE),
  2. the advisory link lock on tenant, type, source and source ID,
  3. core.source_ref and core.link_suggestion rows.
FOR UPDATE conflicts with FOR KEY SHARE, so a delete waits for an open link and then sees its
core.source_ref row (no orphan). All functions take the same order, so no deadlock. The accept
branch of 0027 and the source branch of 0030 now take the advisory lock that 0042 takes, so
one source record gets one link. 0042 stays as it is: its comment on KEY SHARE is true now.

Revision ID: 0048
Revises: 0047
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

_LOCK = (
    "PERFORM pg_advisory_xact_lock(hashtextextended("
    "concat_ws('|', 'link', v_tenant, {type}, {source}, {source_id}), 0));"
)

# Returns 0 decided, -1 unknown suggestion (or registry record gone), -2 decided before,
# -3 source record linked already (the suggestion stays pending).
_DECIDE = """
CREATE OR REPLACE FUNCTION core.admin_decide_link_suggestion(p_id uuid, p_accept boolean)
RETURNS integer
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
  r core.link_suggestion;
BEGIN
  IF v_tenant IS NULL OR ('admin' = ANY(
       string_to_array(current_setting('app.roles', true), ','))) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  IF p_accept THEN
    SELECT * INTO r FROM core.link_suggestion
      WHERE tenant_id = v_tenant AND id = p_id AND status = 'pending';
    IF FOUND THEN
      IF r.entity_type = 'client' THEN
        PERFORM 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.id = r.entity_id
          FOR KEY SHARE;
      ELSE
        PERFORM 1 FROM core.project p WHERE p.tenant_id = v_tenant AND p.id = r.entity_id
          FOR KEY SHARE;
      END IF;
      IF NOT FOUND THEN
        RETURN -1;
      END IF;
      __LOCK__
      IF EXISTS (SELECT 1 FROM core.source_ref x WHERE x.tenant_id = v_tenant
                 AND x.entity_type = r.entity_type AND x.source = r.source
                 AND x.source_id = r.source_id) THEN
        RETURN -3;
      END IF;
    END IF;
  END IF;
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
""".replace(
    "__LOCK__", _LOCK.format(type="r.entity_type", source="r.source", source_id="r.source_id")
)

# Row lock first, then the deletes; the checks and return codes of 0030 stay.
_DELETE = """
CREATE OR REPLACE FUNCTION core.admin_delete_registry_record(p_type text, p_id uuid)
RETURNS integer
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
BEGIN
  IF v_tenant IS NULL OR ('admin' = ANY(
       string_to_array(current_setting('app.roles', true), ','))) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  IF p_type = 'client' THEN
    PERFORM 1 FROM core.client c WHERE c.tenant_id = v_tenant AND c.id = p_id
      AND c.source = 'aiad' FOR UPDATE;
  ELSIF p_type = 'project' THEN
    PERFORM 1 FROM core.project p WHERE p.tenant_id = v_tenant AND p.id = p_id
      AND p.source = 'aiad' FOR UPDATE;
  END IF;
  IF NOT FOUND THEN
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

_LINK_CHECK = "    IF EXISTS (SELECT 1 FROM core.source_ref r WHERE r.tenant_id = v_tenant\n"


def _create_with_lock() -> str:
    """The 0030 create function with the link lock before its 'already linked' check."""
    body = _old("0030_aiad_registry_admin.py", "_CREATE")
    if body.count(_LINK_CHECK) != 1:
        raise RuntimeError("the 0030 create function changed; the anchor is gone")
    lock = "    " + _LOCK.format(type="p_type", source="p_source", source_id="p_source_id") + "\n"
    return body.replace(_LINK_CHECK, lock + _LINK_CHECK)


def _old(module: str, name: str) -> str:
    spec = spec_from_file_location(name, Path(__file__).with_name(module))
    assert spec is not None and spec.loader is not None  # noqa: S101
    loaded = module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return (
        str(getattr(loaded, name))
        .replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
        .replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    )


def upgrade() -> None:
    # CREATE OR REPLACE keeps owner and grants; the grants of 0027 and 0030 stay.
    op.execute(_DECIDE)
    op.execute(_create_with_lock())
    op.execute(_DELETE)


def downgrade() -> None:
    op.execute(_old("0027_link_suggestion_admin.py", "_DECIDE"))
    op.execute(_old("0030_aiad_registry_admin.py", "_CREATE"))
    op.execute(_old("0030_aiad_registry_admin.py", "_DELETE"))
