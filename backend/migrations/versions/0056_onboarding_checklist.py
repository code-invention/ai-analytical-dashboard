"""Tenant onboarding checklist and the step that sets a tenant live (AIAD-211, REQ-085).

`app.onboarding_checklist` holds the configuration items of a tenant: the named contact, the
planned sources and the review of the excluded-pages list. The Entra group item is read from
`app.tenant_group_map`. Only an Admin of the tenant reads and writes the row (REQ-066).
`completed_at` is set once and never cleared: a live tenant is not locked out by a later edit.

aiad_app cannot write `app.tenant`. `app.complete_onboarding()` runs as its owner, takes the
tenant from the session only, and sets `live` only when the row has `completed_at` and the four
items hold in SQL (contact, planned sources, excluded-pages review, admin and management groups).

Live tenant rule: a tenant that has stored access (a `connector_credential` row), or is already
`live`, gets a completed row and the status `live`, so it keeps its connections. A bare
`app.connector` row is not enough: the CLI, pause and filter edits create such rows without
access. No tenant is named here. The row is complete, but its items may be open: the Admin
fills them in later, and the checklist never re-opens an item that is done.

The tenant status change is one-way: downgrade drops the table and the function, but it does
not set a tenant back to `onboarding`.

Revision ID: 0056
Revises: 0055
"""

from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0056 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"
_T = "app.onboarding_checklist"

_SQL = f"""
CREATE TABLE {_T} (
  tenant_id text PRIMARY KEY CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  contact_name text NOT NULL DEFAULT '' CHECK (length(contact_name) <= 200),
  contact_email text NOT NULL DEFAULT '' CHECK (length(contact_email) <= 254),
  planned_sources text[] NOT NULL DEFAULT '{{}}' CHECK (cardinality(planned_sources) <= 6),
  excluded_pages_reviewed boolean NOT NULL DEFAULT false,
  completed_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);
"""

_COMPLETE_FN = """
CREATE FUNCTION app.complete_onboarding() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  t text := NULLIF(current_setting('app.tenant_id', true), '');
  changed integer;
BEGIN
  IF t IS NULL OR ('admin' = ANY(string_to_array(current_setting('app.roles', true), ',')))
     IS NOT TRUE THEN
    RAISE EXCEPTION 'role admin required' USING ERRCODE = '42501';
  END IF;
  UPDATE app.tenant SET status = 'live'
   WHERE tenant_id = t AND status = 'onboarding'
     AND EXISTS (SELECT 1 FROM app.onboarding_checklist c
                 WHERE c.tenant_id = t AND c.completed_at IS NOT NULL
                   AND c.contact_name <> '' AND c.contact_email <> ''
                   AND cardinality(c.planned_sources) > 0
                   AND c.excluded_pages_reviewed)
     AND EXISTS (SELECT 1 FROM app.tenant_group_map m
                 WHERE m.tenant_id = t AND m.role = 'admin')
     AND EXISTS (SELECT 1 FROM app.tenant_group_map m
                 WHERE m.tenant_id = t AND m.role = 'management');
  GET DIAGNOSTICS changed = ROW_COUNT;
  RETURN changed > 0;
END
$$;
"""

# Live tenant rule: runs as the migration owner, before RLS matters.
_BACKFILL = """
UPDATE app.tenant SET status = 'live'
 WHERE tenant_id IN (SELECT DISTINCT tenant_id FROM app.connector_credential);
INSERT INTO app.onboarding_checklist (tenant_id, completed_at)
SELECT tenant_id, now() FROM app.tenant WHERE status = 'live'
ON CONFLICT (tenant_id) DO NOTHING;
"""


def upgrade() -> None:
    op.execute(_SQL)
    op.execute(f"ALTER TABLE {_T} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {_T} FORCE ROW LEVEL SECURITY")
    admin = f"({TENANT_MATCH} AND {ADMIN})"
    op.execute(f"CREATE POLICY admin_select ON {_T} FOR SELECT TO aiad_app USING ({admin})")
    op.execute(f"CREATE POLICY admin_insert ON {_T} FOR INSERT TO aiad_app WITH CHECK ({admin})")
    op.execute(
        f"CREATE POLICY admin_update ON {_T} FOR UPDATE TO aiad_app "
        f"USING ({admin}) WITH CHECK ({admin})"
    )
    op.execute(f"REVOKE ALL ON {_T} FROM PUBLIC, aiad_app, aiad_worker")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON {_T} TO aiad_app")
    op.execute(_COMPLETE_FN)
    op.execute("REVOKE ALL ON FUNCTION app.complete_onboarding() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.complete_onboarding() TO aiad_app")
    op.execute(_BACKFILL)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS app.complete_onboarding()")
    op.execute(f"DROP TABLE IF EXISTS {_T}")
