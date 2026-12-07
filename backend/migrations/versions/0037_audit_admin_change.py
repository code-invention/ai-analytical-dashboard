"""Allow step_type 'admin_change' on app.audit_event (AIAD-367, REQ-002, REQ-055).

Revision ID: 0037
Revises: 0036
"""

from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

_CHECK = "audit_event_step_type_check"
_AI_TYPES = "'question', 'model_call', 'tool_call', 'sql', 'approval'"


def upgrade() -> None:
    op.execute(f"ALTER TABLE app.audit_event DROP CONSTRAINT {_CHECK}")
    op.execute(
        f"ALTER TABLE app.audit_event ADD CONSTRAINT {_CHECK}"
        f" CHECK (step_type IN ({_AI_TYPES}, 'admin_change'))"
    )


def downgrade() -> None:
    # The table is append-only: never delete rows here. Fail fast and say why.
    op.execute(
        """
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM app.audit_event WHERE step_type = 'admin_change') THEN
    RAISE EXCEPTION 'Cannot downgrade 0037: app.audit_event holds admin_change rows';
  END IF;
END $$
"""
    )
    op.execute(f"ALTER TABLE app.audit_event DROP CONSTRAINT {_CHECK}")
    op.execute(
        f"ALTER TABLE app.audit_event ADD CONSTRAINT {_CHECK} CHECK (step_type IN ({_AI_TYPES}))"
    )
