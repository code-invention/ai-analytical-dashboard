"""The name and the order of the stage of a deal (AIAD-530, REQ-006, REQ-016).

`core.deal.stage` holds the HubSpot stage ID, which is a number for the stage of a custom
pipeline. The HubSpot mapper writes the stage name and the display order of the stage at the end
of each run, from the stored pipeline stages. Both columns are NULL for a deal whose stage is
not stored. Table grants and policies do not change.

Revision ID: 0066
Revises: 0065
"""

from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE core.deal ADD COLUMN stage_label text, ADD COLUMN stage_position integer"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE core.deal DROP COLUMN IF EXISTS stage_label,"
        " DROP COLUMN IF EXISTS stage_position"
    )
