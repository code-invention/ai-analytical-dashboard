"""Add the MOCO user role name to core.person (AIAD-268, REQ-003, OQ-45).

The table policy covers the new column; no RLS change.

Revision ID: 0020
Revises: 0019
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE core.person ADD COLUMN IF NOT EXISTS role text")


def downgrade() -> None:
    op.execute("ALTER TABLE core.person DROP COLUMN IF EXISTS role")
