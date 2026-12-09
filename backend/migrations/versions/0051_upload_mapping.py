"""Confirm an upload mapping and load the rows as Management (AIAD-197, REQ-047, REQ-077).

`app.upload` gets the confirmed mapping and the dataset it loaded. Management of the tenant may
update only four columns of it: `status`, `mapping`, `dataset_id` and `file_deleted_at`.
aiad_app has no grant on the core tables (REQ-067), so the load goes through two narrow
SECURITY DEFINER functions, as in 0019. Each takes the tenant from app.tenant_id and checks
app.roles itself. The confirm request calls them in one transaction, so a failed load leaves no
dataset. Replacing a dataset is AIAD-198.

Revision ID: 0051
Revises: 0050
"""

from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0051 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MGMT = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"
MGMT_TENANT = f"({TENANT_MATCH} AND {MGMT})"

_HEAD = "LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp"
_REQUIRE = """
  IF v_tenant IS NULL
     OR ('management' = ANY(string_to_array(current_setting('app.roles', true), ','))) IS NOT TRUE
  THEN
    RAISE EXCEPTION 'role management required' USING ERRCODE = '42501';
  END IF;"""

# The confirm claims the upload (status loaded, dataset_id set) in the same transaction first.
_CLAIMED = """  IF NOT EXISTS (SELECT 1 FROM app.upload
                 WHERE tenant_id = v_tenant AND dataset_id = p_id
                 AND status = 'loaded' AND file_deleted_at IS NULL) THEN
    RAISE EXCEPTION 'dataset is not the dataset of a claimed upload' USING ERRCODE = '42501';
  END IF;"""

_CREATE = f"""
CREATE FUNCTION core.create_upload_dataset(p_id uuid, p_name text, p_mapping jsonb)
RETURNS void
{_HEAD}
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
BEGIN{_REQUIRE}
{_CLAIMED}
  INSERT INTO core.dataset (id, tenant_id, name, mapping)
    VALUES (p_id, v_tenant, p_name, p_mapping);
END
$$;
"""  # noqa: S608

# p_rows is a JSON array of objects; row numbers continue after p_start.
_LOAD = f"""
CREATE FUNCTION core.load_dataset_rows(p_dataset uuid, p_start integer, p_rows jsonb)
RETURNS void
{_HEAD}
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
BEGIN{_REQUIRE}
  IF jsonb_typeof(p_rows) IS DISTINCT FROM 'array'
     OR EXISTS (SELECT 1 FROM jsonb_array_elements(p_rows) AS e
                WHERE jsonb_typeof(e) IS DISTINCT FROM 'object') THEN
    RAISE EXCEPTION 'rows must be a JSON array of objects' USING ERRCODE = '22023';
  END IF;
{_CLAIMED.replace("p_id", "p_dataset")}
  IF EXISTS (SELECT 1 FROM core.dataset_row
             WHERE tenant_id = v_tenant AND dataset_id = p_dataset AND row_number > p_start) THEN
    RAISE EXCEPTION 'rows after p_start exist already' USING ERRCODE = '23505';
  END IF;
  INSERT INTO core.dataset_row (tenant_id, dataset_id, row_number, data)
    SELECT v_tenant, p_dataset, p_start + t.n::integer, t.e
    FROM jsonb_array_elements(p_rows) WITH ORDINALITY AS t (e, n);
END
$$;
"""  # noqa: S608

_FUNCTIONS = (
    "core.create_upload_dataset(uuid, text, jsonb)",
    "core.load_dataset_rows(uuid, integer, jsonb)",
)


def upgrade() -> None:
    op.execute("ALTER TABLE app.upload ADD COLUMN mapping jsonb, ADD COLUMN dataset_id uuid")
    op.execute(
        "GRANT UPDATE (status, mapping, dataset_id, file_deleted_at) ON app.upload TO aiad_app"
    )
    op.execute(
        "CREATE POLICY mgmt_update ON app.upload FOR UPDATE TO aiad_app"
        f" USING {MGMT_TENANT} WITH CHECK {MGMT_TENANT}"
    )
    for sql in (_CREATE, _LOAD):
        op.execute(sql)
    for signature in _FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO aiad_app")


def downgrade() -> None:
    for signature in reversed(_FUNCTIONS):
        op.execute(f"DROP FUNCTION IF EXISTS {signature}")
    op.execute("DROP POLICY IF EXISTS mgmt_update ON app.upload")
    op.execute("REVOKE UPDATE ON app.upload FROM aiad_app")
    op.execute(
        "ALTER TABLE app.upload DROP COLUMN IF EXISTS mapping, DROP COLUMN IF EXISTS dataset_id"
    )
