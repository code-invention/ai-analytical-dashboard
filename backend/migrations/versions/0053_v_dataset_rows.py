"""Replace a dataset on re-upload and expose the rows in curated views (AIAD-198, REQ-048, REQ-049).

`core.dataset.uploaded_at` is the date of the last upload that filled the dataset; the AI shows
it as freshness. `core.replace_dataset` swaps the mapping and removes the old rows. The confirm
request calls it and `core.load_dataset_rows` (0051) in one transaction, so a failed load keeps
the old rows. Like the functions of 0051 it takes the tenant from app.tenant_id and needs the
management role.

`curated.v_dataset_rows` lists the mapped rows and `curated.v_dataset` lists the datasets. As the
views of 0050 they run as aiad_curated_owner, so RLS of the core tables applies: Management of
the session tenant only. aiad_app and aiad_ai get SELECT only.

Revision ID: 0053
Revises: 0052
"""

from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

# The confirm claims the upload (status loaded, dataset_id set) in the same transaction first.
_CLAIMED = """  IF NOT EXISTS (SELECT 1 FROM app.upload
                 WHERE tenant_id = v_tenant AND dataset_id = p_dataset
                 AND status = 'loaded' AND file_deleted_at IS NULL) THEN
    RAISE EXCEPTION 'dataset is not the dataset of a claimed upload' USING ERRCODE = '42501';
  END IF;"""

_REPLACE = f"""
CREATE FUNCTION core.replace_dataset(p_dataset uuid, p_mapping jsonb)
RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_tenant text := NULLIF(current_setting('app.tenant_id', true), '');
BEGIN
  IF v_tenant IS NULL
     OR ('management' = ANY(string_to_array(current_setting('app.roles', true), ','))) IS NOT TRUE
  THEN
    RAISE EXCEPTION 'role management required' USING ERRCODE = '42501';
  END IF;
{_CLAIMED}
  -- The UPDATE locks the dataset, so two replacements of one dataset run one after the other.
  UPDATE core.dataset SET mapping = p_mapping, uploaded_at = now()
    WHERE id = p_dataset AND tenant_id = v_tenant;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'dataset not found' USING ERRCODE = 'P0002';
  END IF;
  DELETE FROM core.dataset_row WHERE dataset_id = p_dataset AND tenant_id = v_tenant;
END
$$;
"""  # noqa: S608

_VIEWS = {
    "v_dataset_rows": """
SELECT r.tenant_id, r.dataset_id, d.name AS dataset_name, d.uploaded_at, r.row_number, r.data
FROM core.dataset_row r
JOIN core.dataset d ON d.tenant_id = r.tenant_id AND d.id = r.dataset_id
""",
    "v_dataset": """
SELECT d.tenant_id, d.id AS dataset_id, d.name, d.uploaded_at, d.mapping,
       (SELECT count(*) FROM core.dataset_row r
        WHERE r.tenant_id = d.tenant_id AND r.dataset_id = d.id) AS row_count
FROM core.dataset d
""",
}
_SIGNATURE = "core.replace_dataset(uuid, jsonb)"


def upgrade() -> None:
    op.execute("ALTER TABLE core.dataset ADD COLUMN uploaded_at timestamptz NOT NULL DEFAULT now()")
    # A dataset of 0051 was uploaded when it was created.
    op.execute("UPDATE core.dataset SET uploaded_at = created_at")
    op.execute(_REPLACE)
    op.execute(f"REVOKE ALL ON FUNCTION {_SIGNATURE} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {_SIGNATURE} TO aiad_app")
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    for name, select in _VIEWS.items():
        op.execute(f"CREATE VIEW curated.{name} AS {select}")
    op.execute("RESET ROLE")
    names = ", ".join(f"curated.{name}" for name in _VIEWS)
    op.execute(f"GRANT SELECT ON {names} TO aiad_app, aiad_ai")


def downgrade() -> None:
    for name in reversed(_VIEWS):
        op.execute(f"DROP VIEW IF EXISTS curated.{name}")
    op.execute(f"DROP FUNCTION IF EXISTS {_SIGNATURE}")
    op.execute("ALTER TABLE core.dataset DROP COLUMN IF EXISTS uploaded_at")
