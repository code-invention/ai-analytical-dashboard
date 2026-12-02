"""Dashboards, view-only shares and widgets with row-level security (REQ-033, REQ-026, REQ-024).

Revision ID: 0025
Revises: 0024
"""

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0025 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"
USER_ID = "NULLIF(current_setting('app.user_id', true), '')"
BASE = f"{TENANT_MATCH} AND {MANAGEMENT}"

_TABLES_SQL = """
CREATE TABLE app.dashboard (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  owner_id uuid NOT NULL,
  title text NOT NULL CHECK (title <> '' AND length(title) <= 200),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, tenant_id),
  UNIQUE (id, tenant_id, owner_id),
  FOREIGN KEY (tenant_id, owner_id) REFERENCES app.user_account (tenant_id, user_id)
    ON DELETE CASCADE
);

-- owner_id is repeated here so the share policies never read app.dashboard (no policy cycle).
CREATE TABLE app.dashboard_share (
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  dashboard_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  user_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (dashboard_id, user_id),
  CHECK (user_id <> owner_id),
  FOREIGN KEY (dashboard_id, tenant_id, owner_id)
    REFERENCES app.dashboard (id, tenant_id, owner_id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, user_id) REFERENCES app.user_account (tenant_id, user_id)
    ON DELETE CASCADE
);
CREATE INDEX dashboard_share_user_idx ON app.dashboard_share (tenant_id, user_id);

CREATE TABLE app.widget (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  dashboard_id uuid NOT NULL,
  spec jsonb NOT NULL,
  x integer NOT NULL DEFAULT 0 CHECK (x >= 0),
  y integer NOT NULL DEFAULT 0 CHECK (y >= 0),
  created_by text NOT NULL DEFAULT 'user' CHECK (created_by IN ('user', 'ai_approved')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (dashboard_id, tenant_id) REFERENCES app.dashboard (id, tenant_id)
    ON DELETE CASCADE
);
CREATE INDEX widget_dashboard_idx ON app.widget (dashboard_id);
"""

_OWNS = (
    "EXISTS (SELECT 1 FROM app.dashboard d WHERE d.id = widget.dashboard_id"  # noqa: S608
    f" AND d.owner_id::text = {USER_ID})"
)
_SEES = "EXISTS (SELECT 1 FROM app.dashboard d WHERE d.id = widget.dashboard_id)"


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in ("dashboard", "dashboard_share", "widget"):
        op.execute(f"ALTER TABLE app.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE app.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON app.{table} FROM aiad_app, aiad_worker, aiad_ai")
    op.execute("GRANT SELECT, DELETE ON app.dashboard, app.widget TO aiad_app")
    op.execute("GRANT INSERT (tenant_id, owner_id, title) ON app.dashboard TO aiad_app")
    op.execute("GRANT UPDATE (title, updated_at) ON app.dashboard TO aiad_app")
    op.execute("GRANT SELECT ON app.dashboard_share TO aiad_app")
    op.execute(
        "GRANT INSERT (tenant_id, dashboard_id, owner_id, user_id) ON app.dashboard_share"
        " TO aiad_app"
    )
    op.execute(
        "GRANT INSERT (tenant_id, dashboard_id, spec, x, y, created_by) ON app.widget TO aiad_app"
    )
    op.execute("GRANT UPDATE (spec, x, y, updated_at) ON app.widget TO aiad_app")

    # A dashboard is visible to its owner and to users it is shared with; only the owner writes.
    own = f"{BASE} AND owner_id::text = {USER_ID}"
    shared = (
        "EXISTS (SELECT 1 FROM app.dashboard_share s WHERE s.dashboard_id = dashboard.id"  # noqa: S608
        f" AND s.user_id::text = {USER_ID})"
    )
    op.execute(
        "CREATE POLICY visible ON app.dashboard FOR SELECT TO aiad_app"
        f" USING ({BASE} AND (owner_id::text = {USER_ID} OR {shared}))"
    )
    op.execute(
        f"CREATE POLICY owner_insert ON app.dashboard FOR INSERT TO aiad_app WITH CHECK ({own})"
    )
    op.execute(
        f"CREATE POLICY owner_update ON app.dashboard FOR UPDATE TO aiad_app"
        f" USING ({own}) WITH CHECK ({own})"
    )
    op.execute(f"CREATE POLICY owner_delete ON app.dashboard FOR DELETE TO aiad_app USING ({own})")

    op.execute(
        "CREATE POLICY visible ON app.dashboard_share FOR SELECT TO aiad_app"
        f" USING ({BASE} AND (user_id::text = {USER_ID} OR owner_id::text = {USER_ID}))"
    )
    op.execute(
        "CREATE POLICY owner_insert ON app.dashboard_share FOR INSERT TO aiad_app"
        f" WITH CHECK ({BASE} AND owner_id::text = {USER_ID})"
    )

    # The subquery on app.dashboard runs under its own policies: visible rows only.
    op.execute(
        f"CREATE POLICY visible ON app.widget FOR SELECT TO aiad_app USING ({BASE} AND {_SEES})"
    )
    op.execute(
        f"CREATE POLICY owner_insert ON app.widget FOR INSERT TO aiad_app"
        f" WITH CHECK ({BASE} AND {_OWNS})"
    )
    op.execute(
        f"CREATE POLICY owner_update ON app.widget FOR UPDATE TO aiad_app"
        f" USING ({BASE} AND {_OWNS}) WITH CHECK ({BASE} AND {_OWNS})"
    )
    op.execute(
        f"CREATE POLICY owner_delete ON app.widget FOR DELETE TO aiad_app"
        f" USING ({BASE} AND {_OWNS})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.widget, app.dashboard_share, app.dashboard")
