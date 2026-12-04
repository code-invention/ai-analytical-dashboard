"""Widget proposals app.widget_proposal: the record that lets the API apply an AI widget (REQ-043).

The agent proposes through an interrupt; the API stores the pending proposal here (spec, spec hash,
proposing user) and, on approval, records the approver. The API writes the widget as aiad_app only
when the approval matches the proposing user and the spec hash. aiad_ai has no access.

Revision ID: 0035
Revises: 0034
"""

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0035 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"
USER_ID = "NULLIF(current_setting('app.user_id', true), '')"
BASE = f"{TENANT_MATCH} AND {MANAGEMENT}"
OWN = f"{BASE} AND user_id::text = {USER_ID}"

_SQL = """
CREATE TABLE app.widget_proposal (
  id uuid PRIMARY KEY,
  tenant_id text NOT NULL CHECK (tenant_id <> ''),
  user_id uuid NOT NULL,
  session_id uuid NOT NULL REFERENCES app.chat_session (id) ON DELETE CASCADE,
  dashboard_id uuid NOT NULL,
  target_widget_id uuid,
  spec jsonb NOT NULL,
  spec_hash text NOT NULL CHECK (spec_hash ~ '^[0-9a-f]{64}$'),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
  approver_id uuid,
  decided_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, user_id) REFERENCES app.user_account (tenant_id, user_id)
    ON DELETE CASCADE,
  FOREIGN KEY (dashboard_id, tenant_id) REFERENCES app.dashboard (id, tenant_id)
    ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, approver_id) REFERENCES app.user_account (tenant_id, user_id),
  CHECK ((status = 'pending') = (approver_id IS NULL AND decided_at IS NULL))
);
CREATE INDEX widget_proposal_user_idx ON app.widget_proposal (tenant_id, user_id, status);
"""


def upgrade() -> None:
    t = "app.widget_proposal"
    op.execute(_SQL)
    op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
    op.execute(f"REVOKE ALL ON {t} FROM PUBLIC, aiad_app, aiad_worker, aiad_ai")
    op.execute(f"GRANT SELECT ON {t} TO aiad_app")
    op.execute(
        f"GRANT INSERT (id, tenant_id, user_id, session_id, dashboard_id, target_widget_id,"
        f" spec, spec_hash) ON {t} TO aiad_app"
    )
    op.execute(f"GRANT UPDATE (status, approver_id, decided_at) ON {t} TO aiad_app")
    # The whole tenant can see a row, so a second user gets 403 (not 404) on a foreign proposal.
    op.execute(f"CREATE POLICY visible ON {t} FOR SELECT TO aiad_app USING ({BASE})")
    op.execute(f"CREATE POLICY own_insert ON {t} FOR INSERT TO aiad_app WITH CHECK ({OWN})")
    op.execute(
        f"CREATE POLICY own_update ON {t} FOR UPDATE TO aiad_app USING ({OWN}) WITH CHECK ({OWN})"
    )
    # An approved AI widget is marked as such, also when it replaces a user widget.
    op.execute("GRANT UPDATE (created_by) ON app.widget TO aiad_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (created_by) ON app.widget FROM aiad_app")
    op.execute("DROP TABLE IF EXISTS app.widget_proposal")
