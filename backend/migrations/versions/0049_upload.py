"""Uploaded CSV and XLSX files: one row per stored original, with RLS (AIAD-196, REQ-046).

The row holds metadata only; the file lives in the tenant folder of the uploads volume under
the server-made `storage_name`. Management of the tenant reads and inserts rows. The worker
reads rows and sets `file_deleted_at` (cleanup after 7 days unconfirmed, OQ-33); it writes no
other column.

Revision ID: 0049
Revises: 0048
"""

from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0049 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MGMT = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"

_SQL = """
CREATE TABLE app.upload (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  uploaded_by uuid NOT NULL,
  file_name text NOT NULL CHECK (char_length(file_name) BETWEEN 1 AND 255),
  kind text NOT NULL CHECK (kind IN ('csv', 'xlsx')),
  size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  storage_name text NOT NULL CHECK (storage_name ~ '^[0-9a-f]{32}[.](csv|xlsx)$'),
  status text NOT NULL DEFAULT 'received'
    CHECK (status IN ('received', 'mapping_proposed', 'loaded', 'rejected')),
  created_at timestamptz NOT NULL DEFAULT now(),
  file_deleted_at timestamptz
);
CREATE INDEX upload_cleanup_idx ON app.upload (created_at) WHERE file_deleted_at IS NULL;
"""


def upgrade() -> None:
    t = "app.upload"
    op.execute(_SQL)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute(f"GRANT SELECT, INSERT ON {t} TO aiad_app")
    op.execute(f"GRANT SELECT ON {t} TO aiad_worker")
    op.execute(f"GRANT UPDATE (file_deleted_at) ON {t} TO aiad_worker")
    mgmt = f"({TENANT_MATCH} AND {MGMT})"
    op.execute(f"CREATE POLICY mgmt_select ON {t} FOR SELECT TO aiad_app USING ({mgmt})")
    op.execute(f"CREATE POLICY mgmt_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({mgmt})")
    op.execute(
        f"CREATE POLICY worker_select ON {t} FOR SELECT TO aiad_worker USING ({TENANT_MATCH})"
    )
    op.execute(
        f"CREATE POLICY worker_update ON {t} FOR UPDATE TO aiad_worker"
        f" USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.upload")
