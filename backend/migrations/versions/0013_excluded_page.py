"""TeamOS excluded pages per tenant, with RLS (REQ-057, REQ-005, ADR-007).

Revision ID: 0013
Revises: 0012
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0013 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"
ADMIN_OR_MANAGEMENT = (
    "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin', 'management']"
)

_SQL = """
-- page_id is the normalised Notion page ID: 32 lower-case hex characters, no dashes.
CREATE TABLE app.excluded_page (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  page_id text NOT NULL CHECK (page_id ~ '^[0-9a-f]{32}$'),
  title text CHECK (title <> '' AND length(title) <= 300),
  added_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, page_id)
);
"""


def upgrade() -> None:
    op.execute(_SQL)
    t = "app.excluded_page"
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM aiad_app, aiad_worker")
    admin = f"({TENANT_MATCH} AND {ADMIN})"
    # Admin or Management read the list (architecture 3.2); only an Admin adds or removes.
    # The worker only reads, for the connector. The import command runs as the owner role.
    op.execute(f"GRANT SELECT, INSERT, DELETE ON {t} TO aiad_app")
    both = f"({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT})"
    op.execute(f"CREATE POLICY app_select ON {t} FOR SELECT TO aiad_app USING ({both})")
    op.execute(f"CREATE POLICY admin_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({admin})")
    op.execute(f"CREATE POLICY admin_delete ON {t} FOR DELETE TO aiad_app USING ({admin})")
    op.execute(f"GRANT SELECT ON {t} TO aiad_worker")
    op.execute(
        f"CREATE POLICY worker_select ON {t} FOR SELECT TO aiad_worker USING ({TENANT_MATCH})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.excluded_page")
