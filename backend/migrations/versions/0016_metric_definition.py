"""Versioned metric definitions with Management approval, and seed drafts (REQ-020, REQ-019).

Revision ID: 0016
Revises: 0014
"""

from alembic import op

revision = "0016"
# Set at merge-in: becomes "0015" once AIAD-244 (0015) is on development.
down_revision = "0014"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0016 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
ROLES = "string_to_array(current_setting('app.roles', true), ',')"
ADMIN = f"{ROLES} && ARRAY['admin']"
MANAGEMENT = f"{ROLES} && ARRAY['management']"
ADMIN_OR_MANAGEMENT = f"{ROLES} && ARRAY['admin', 'management']"
USER_ID = "NULLIF(current_setting('app.user_id', true), '')"

_TABLE_SQL = """
CREATE TABLE app.metric_definition (
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  key text NOT NULL CHECK (key ~ '^[a-z][a-z_]{0,63}$'),
  version integer NOT NULL CHECK (version >= 1),
  text text NOT NULL CHECK (text <> '' AND length(text) <= 4000),
  status text NOT NULL CHECK (status IN ('draft', 'approved')),
  created_by text NOT NULL CHECK (created_by <> ''),
  created_at timestamptz NOT NULL DEFAULT now(),
  approver text,
  approved_at timestamptz,
  PRIMARY KEY (tenant_id, key, version),
  CHECK (
    (status = 'draft' AND approver IS NULL AND approved_at IS NULL)
    OR (status = 'approved' AND approver IS NOT NULL AND approved_at IS NOT NULL)
  ),
  -- Four eyes: nobody approves a version they created. A CHECK holds for every role and path.
  CHECK (approver IS DISTINCT FROM created_by)
);
"""

# Seed drafts (version 1) of the nine metrics; management approves them (AIAD-150).
# The first three match the curated views of AIAD-140 and state their limits.
_DRAFTS = {
    "utilization": (
        "Booked hours divided by available hours, per month, for a person, team, client or"
        " project. Available hours are the contract hours per working day minus absences."
        " Draft limits: public holidays are not deducted (no holiday data yet), and a"
        " 5-day week is assumed (weekly target divided by 5), which is wrong for 4-day"
        " part-time contracts."
    ),
    "billable_ratio": (
        "Billable hours divided by booked hours, per month, for a person, team, client or"
        " project. Hours come from MOCO time entries; the billable flag is the MOCO flag."
    ),
    "budget_burn": (
        "Cumulative booked hours divided by the hours budget, per month, for a project or"
        " client. Draft limits: hours only (the MOCO budget type of OQ-07 is not applied);"
        " only projects with an hours budget count in the ratio; the booked hours of a"
        " client count all its projects."
    ),
    "revenue": "Invoiced revenue per month, by client and project. Not yet defined.",
    "revenue_forecast": "Expected revenue from open budgets and pipeline. Not yet defined.",
    "project_margin": "Revenue minus internal cost of booked hours. Not yet defined.",
    "unbilled_hours": "Booked billable hours not yet invoiced. Not yet defined.",
    "pipeline": "Open HubSpot deal value, weighted by stage. Not yet defined.",
    "delivery_health": "A delivery score from Jira issue flow. Not yet defined.",
}


def _seed_sql() -> str:
    # The texts are constants above and hold no quote character.
    values = ", ".join(f"('{key}', '{text}')" for key, text in _DRAFTS.items())
    return (
        "INSERT INTO app.metric_definition (tenant_id, key, version, text, status, created_by)"  # noqa: S608
        " SELECT t.tenant_id, d.key, 1, d.text, 'draft', 'system-seed' FROM app.tenant t"
        f" CROSS JOIN (VALUES {values}) AS d (key, text)"
    )


def upgrade() -> None:
    t = "app.metric_definition"
    op.execute(_TABLE_SQL)
    # The owner role has BYPASSRLS; the seed runs before the policies exist anyway.
    op.execute(_seed_sql())
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM aiad_app, aiad_worker, aiad_ai")
    # Admin and Management read. An Admin adds drafts only. Management approves a draft:
    # only status, approver and approved_at can change, and the approver is the session user.
    op.execute(f"GRANT SELECT ON {t} TO aiad_app")
    op.execute(
        f"GRANT INSERT (tenant_id, key, version, text, status, created_by) ON {t} TO aiad_app"
    )
    op.execute(f"GRANT UPDATE (status, approver, approved_at) ON {t} TO aiad_app")
    both = f"({TENANT_MATCH} AND {ADMIN_OR_MANAGEMENT})"
    op.execute(f"CREATE POLICY app_select ON {t} FOR SELECT TO aiad_app USING ({both})")
    op.execute(
        f"CREATE POLICY admin_insert ON {t} FOR INSERT TO aiad_app"
        f" WITH CHECK ({TENANT_MATCH} AND {ADMIN} AND status = 'draft'"
        f" AND created_by = {USER_ID})"
    )
    op.execute(
        f"CREATE POLICY management_approve ON {t} FOR UPDATE TO aiad_app"
        f" USING ({TENANT_MATCH} AND {MANAGEMENT} AND status = 'draft')"
        f" WITH CHECK ({TENANT_MATCH} AND {MANAGEMENT} AND status = 'approved'"
        f" AND approver = {USER_ID})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.metric_definition")
