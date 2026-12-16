"""Remove the onboarding checklist and its gate (REQ-085, Tech Lead 2026-12-16).

The Tech Lead removed the setup gate: an Admin connects a source on the Data sources page, and
no checklist comes before it. This migration drops `app.onboarding_checklist` and
`app.complete_onboarding()`. The table held the contact name and email of each tenant, and
nothing read them, so the rows go with the table.

`app.tenant.status` stays, and no code reads it. `aiad tenants live-keys` and the management
evaluation set take a tenant as live when it has stored access (a `connector_credential` row).
Migration 0056 set a tenant live when it had stored access, and the checklist set a tenant live
too. The new rule is narrower: stored access only, read from the data on each call.

Downgrade restores the table, the policies and the function of 0056, without the dropped rows.
It also runs the live tenant rule of 0056 again: a tenant that stored access after this
migration keeps its connections under the old guard. SQL is inline on purpose: a later code
change must not alter what 0061 does.

Revision ID: 0061
Revises: 0060
"""

from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None

_T = "app.onboarding_checklist"
_STATUS_COMMENT = (
    "Not read since migration 0061. A tenant is live when it has a connector_credential row."
)

# The objects of migration 0056, for the downgrade.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ADMIN = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['admin']"

_TABLE = f"""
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

# The live tenant rule of 0056: stored access, or already live, gives a completed row.
_BACKFILL = """
UPDATE app.tenant SET status = 'live'
 WHERE tenant_id IN (SELECT DISTINCT tenant_id FROM app.connector_credential);
INSERT INTO app.onboarding_checklist (tenant_id, completed_at)
SELECT tenant_id, now() FROM app.tenant WHERE status = 'live'
ON CONFLICT (tenant_id) DO NOTHING;
"""


def upgrade() -> None:
    op.execute("DROP FUNCTION app.complete_onboarding()")
    op.execute(f"DROP TABLE {_T}")
    op.execute(f"COMMENT ON COLUMN app.tenant.status IS '{_STATUS_COMMENT}'")


def downgrade() -> None:
    op.execute("COMMENT ON COLUMN app.tenant.status IS NULL")
    op.execute(_TABLE)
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
