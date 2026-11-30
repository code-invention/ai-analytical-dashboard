"""Per-entity record counts on app.sync_run (REQ-007).

Revision ID: 0018
Revises: 0017
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # {entity: {read, written, unchanged}}; the totals stay in the records_* columns.
    op.execute("ALTER TABLE app.sync_run ADD COLUMN counts jsonb NOT NULL DEFAULT '{}'::jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE app.sync_run DROP COLUMN IF EXISTS counts")
