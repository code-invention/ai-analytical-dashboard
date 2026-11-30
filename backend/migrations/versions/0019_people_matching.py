"""Functions for people matching (AIAD-139, REQ-018, ADR-003).

aiad_app has no grant on the core tables (REQ-053), so the people-mapping screen of an Admin
reaches them through narrow SECURITY DEFINER functions. Each function takes the tenant from
app.tenant_id and checks app.roles itself. The worker reads the Entra users the same way,
because aiad_worker has no grant on app.user_account.

Revision ID: 0019
Revises: 0018
"""

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

_HEAD = "LANGUAGE {lang} {volatility} SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
_ROLE = "string_to_array(current_setting('app.roles', true), ',')"
_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')"


def _require(role: str) -> str:
    return (
        f"IF {_TENANT} IS NULL OR ('{role}' = ANY({_ROLE})) IS NOT TRUE THEN\n"
        f"    RAISE EXCEPTION 'role {role} required' USING ERRCODE = '42501';\n  END IF;"
    )


_ENTRA = f"""
CREATE FUNCTION app.worker_entra_users()
RETURNS TABLE (out_object_id text, out_name text, out_email text)
{_HEAD.format(lang="plpgsql", volatility="STABLE")}
AS $$
BEGIN
  {_require("worker")}
  RETURN QUERY SELECT u.entra_object_id, u.display_name, u.email
    FROM app.user_account u WHERE u.tenant_id = {_TENANT};
END
$$;
"""  # noqa: S608

# Unmatched: the person has an identity in fewer than two sources.
_UNMATCHED = f"""
CREATE FUNCTION core.admin_unmatched_people()
RETURNS TABLE (out_person_id uuid, out_name text, out_email text, out_sources text[])
{_HEAD.format(lang="plpgsql", volatility="STABLE")}
AS $$
BEGIN
  {_require("admin")}
  RETURN QUERY
    SELECT p.id, p.name, p.email,
           COALESCE(array_agg(DISTINCT i.source ORDER BY i.source)
                    FILTER (WHERE i.source IS NOT NULL), '{{}}')
    FROM core.person p
    LEFT JOIN core.person_identity i ON i.tenant_id = p.tenant_id AND i.person_id = p.id
    WHERE p.tenant_id = {_TENANT}
    GROUP BY p.id, p.name, p.email
    HAVING count(DISTINCT i.source) < 2
    ORDER BY p.name, p.id;
END
$$;
"""  # noqa: S608

# Moves the records of a person without identities to another person and deletes it.
_MERGE = f"""
CREATE FUNCTION core.merge_orphan_person(p_from uuid, p_into uuid)
RETURNS void
{_HEAD.format(lang="plpgsql", volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
BEGIN
  IF v_tenant IS NULL OR (ARRAY['admin', 'worker'] && {_ROLE}) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin or worker required' USING ERRCODE = '42501';
  END IF;
  IF p_from = p_into
     OR NOT EXISTS (SELECT 1 FROM core.person WHERE tenant_id = v_tenant AND id = p_from)
     OR NOT EXISTS (SELECT 1 FROM core.person WHERE tenant_id = v_tenant AND id = p_into)
     OR EXISTS (SELECT 1 FROM core.person_identity
                WHERE tenant_id = v_tenant AND person_id = p_from) THEN
    RETURN;
  END IF;
  INSERT INTO core.team_member (tenant_id, team_id, person_id)
    SELECT tenant_id, team_id, p_into FROM core.team_member
    WHERE tenant_id = v_tenant AND person_id = p_from ON CONFLICT DO NOTHING;
  DELETE FROM core.team_member WHERE tenant_id = v_tenant AND person_id = p_from;
  DELETE FROM core.internal_cost_rate r
    WHERE r.tenant_id = v_tenant AND r.person_id = p_from AND EXISTS (
      SELECT 1 FROM core.internal_cost_rate k
      WHERE k.tenant_id = v_tenant AND k.person_id = p_into AND k.valid_from = r.valid_from);
  UPDATE core.internal_cost_rate SET person_id = p_into
    WHERE tenant_id = v_tenant AND person_id = p_from;
  UPDATE core.employment_contract SET person_id = p_into
    WHERE tenant_id = v_tenant AND person_id = p_from;
  UPDATE core.absence SET person_id = p_into WHERE tenant_id = v_tenant AND person_id = p_from;
  UPDATE core.time_entry SET person_id = p_into WHERE tenant_id = v_tenant AND person_id = p_from;
  UPDATE core.deal SET owner_id = p_into WHERE tenant_id = v_tenant AND owner_id = p_from;
  UPDATE core.issue SET assignee_id = p_into WHERE tenant_id = v_tenant AND assignee_id = p_from;
  DELETE FROM core.person WHERE tenant_id = v_tenant AND id = p_from;
END
$$;
"""  # noqa: S608

# An identity of one source moved to another person: the records of that source follow it.
# Records do not name the external user. When the old person keeps another identity of the
# source, the function changes nothing and the next sync sets person_id again.
_MOVE_RECORDS = f"""
CREATE FUNCTION core.move_source_records(p_from uuid, p_into uuid, p_source text)
RETURNS void
{_HEAD.format(lang="plpgsql", volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
BEGIN
  IF v_tenant IS NULL OR (ARRAY['admin', 'worker'] && {_ROLE}) IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin or worker required' USING ERRCODE = '42501';
  END IF;
  IF p_from = p_into
     OR NOT EXISTS (SELECT 1 FROM core.person WHERE tenant_id = v_tenant AND id = p_into)
     OR EXISTS (SELECT 1 FROM core.person_identity
                WHERE tenant_id = v_tenant AND person_id = p_from AND source = p_source) THEN
    RETURN;
  END IF;
  UPDATE core.employment_contract SET person_id = p_into
    WHERE tenant_id = v_tenant AND person_id = p_from AND source = p_source;
  UPDATE core.absence SET person_id = p_into
    WHERE tenant_id = v_tenant AND person_id = p_from AND source = p_source;
  UPDATE core.time_entry SET person_id = p_into
    WHERE tenant_id = v_tenant AND person_id = p_from AND source = p_source;
  UPDATE core.deal SET owner_id = p_into
    WHERE tenant_id = v_tenant AND owner_id = p_from AND source = p_source;
  UPDATE core.issue SET assignee_id = p_into
    WHERE tenant_id = v_tenant AND assignee_id = p_from AND source = p_source;
END
$$;
"""  # noqa: S608

# Returns -1 for an unknown person, else how many of the pairs exist; it changes nothing
# unless all of them exist.
_SET = f"""
CREATE FUNCTION core.admin_set_identities(p_person uuid, p_sources text[], p_ids text[])
RETURNS integer
{_HEAD.format(lang="plpgsql", volatility="VOLATILE")}
AS $$
DECLARE
  v_tenant text := {_TENANT};
  v_found integer;
  r record;
BEGIN
  {_require("admin")}
  IF NOT EXISTS (SELECT 1 FROM core.person WHERE tenant_id = v_tenant AND id = p_person) THEN
    RETURN -1;
  END IF;
  PERFORM pg_advisory_xact_lock(hashtext('aiad.people.match:' || v_tenant));
  SELECT count(*) INTO v_found FROM core.person_identity i
    JOIN unnest(p_sources, p_ids) AS u (s, e) ON i.source = u.s AND i.external_id = u.e
    WHERE i.tenant_id = v_tenant;
  IF v_found <> cardinality(p_ids) THEN
    RETURN v_found;
  END IF;
  UPDATE core.person_identity i SET manual_override = false
    WHERE i.tenant_id = v_tenant AND i.person_id = p_person AND i.manual_override
      AND NOT EXISTS (SELECT 1 FROM unnest(p_sources, p_ids) AS u (s, e)
                      WHERE u.s = i.source AND u.e = i.external_id);
  FOR r IN SELECT i.id, i.person_id, i.source FROM core.person_identity i
           JOIN unnest(p_sources, p_ids) AS u (s, e) ON i.source = u.s AND i.external_id = u.e
           WHERE i.tenant_id = v_tenant LOOP
    UPDATE core.person_identity SET person_id = p_person, manual_override = true WHERE id = r.id;
    PERFORM core.move_source_records(r.person_id, p_person, r.source);
    PERFORM core.merge_orphan_person(r.person_id, p_person);
  END LOOP;
  RETURN v_found;
END
$$;
"""  # noqa: S608

_GRANTS = (
    ("app.worker_entra_users()", "aiad_worker"),
    ("core.merge_orphan_person(uuid, uuid)", "aiad_worker"),
    ("core.move_source_records(uuid, uuid, text)", "aiad_worker"),
    ("core.admin_unmatched_people()", "aiad_app"),
    ("core.admin_set_identities(uuid, text[], text[])", "aiad_app"),
)


def upgrade() -> None:
    for sql in (_ENTRA, _UNMATCHED, _MERGE, _MOVE_RECORDS, _SET):
        op.execute(sql)
    for signature, role in _GRANTS:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {role}")


def downgrade() -> None:
    for signature, _ in reversed(_GRANTS):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
