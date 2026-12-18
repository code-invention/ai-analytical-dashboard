"""Change sets in app.widget_proposal: several steps and a new dashboard in one proposal (REQ-043).

A proposal now holds `changes` (the steps) and `base_hash` (the state of the dashboard that the
user saw in the preview). Rows from before keep `spec`. A proposal for a new dashboard has no
dashboard until the approval creates it; the approval then writes `dashboard_id`.

A proposal from before that is still pending can no longer be decided: the tool that waits for
it is gone. The upgrade closes it as rejected, with an audit row, so it does not stay open.

Revision ID: 0064
Revises: 0063
"""

from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None

_T = "app.widget_proposal"


def upgrade() -> None:
    op.execute(f"ALTER TABLE {_T} ADD COLUMN IF NOT EXISTS changes jsonb")
    op.execute(
        f"ALTER TABLE {_T} ADD COLUMN IF NOT EXISTS base_hash text"
        " CHECK (base_hash ~ '^[0-9a-f]{64}$')"
    )
    op.execute(f"ALTER TABLE {_T} ALTER COLUMN spec DROP NOT NULL")
    op.execute(f"ALTER TABLE {_T} ALTER COLUMN dashboard_id DROP NOT NULL")
    op.execute(f"ALTER TABLE {_T} DROP CONSTRAINT IF EXISTS widget_proposal_content_check")
    # Exactly one kind: a single spec on a dashboard (before 0064), or a change set with its base.
    op.execute(
        f"ALTER TABLE {_T} ADD CONSTRAINT widget_proposal_content_check CHECK ("
        "(spec IS NOT NULL AND dashboard_id IS NOT NULL AND changes IS NULL AND base_hash IS NULL)"
        " OR (spec IS NULL AND changes IS NOT NULL AND base_hash IS NOT NULL))"
    )
    op.execute(f"GRANT INSERT (changes, base_hash) ON {_T} TO aiad_app")
    op.execute(f"GRANT UPDATE (dashboard_id) ON {_T} TO aiad_app")
    # The owner role writes here; the rows of every tenant are in scope.
    old_pending = "status = 'pending' AND changes IS NULL"
    op.execute(
        "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tool_name, input_summary,"  # noqa: S608
        " status) SELECT tenant_id, user_id::text, 'approval', 'propose_widget',"
        f" 'proposal ' || id || ' closed by migration 0064', 'ok' FROM {_T}"
        f" WHERE {old_pending}"
    )
    op.execute(
        f"UPDATE {_T} SET status = 'rejected', decided_at = now() WHERE {old_pending}"  # noqa: S608
    )


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE (dashboard_id) ON {_T} FROM aiad_app")
    op.execute(f"REVOKE INSERT (changes, base_hash) ON {_T} FROM aiad_app")
    # A change set has no place in the table of before; its decision stays in the audit log.
    op.execute(f"DELETE FROM {_T} WHERE changes IS NOT NULL")  # noqa: S608
    op.execute(f"ALTER TABLE {_T} DROP CONSTRAINT IF EXISTS widget_proposal_content_check")
    op.execute(f"ALTER TABLE {_T} ALTER COLUMN dashboard_id SET NOT NULL")
    op.execute(f"ALTER TABLE {_T} ALTER COLUMN spec SET NOT NULL")
    op.execute(f"ALTER TABLE {_T} DROP COLUMN IF EXISTS base_hash")
    op.execute(f"ALTER TABLE {_T} DROP COLUMN IF EXISTS changes")
