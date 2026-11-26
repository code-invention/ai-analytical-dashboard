"""Drop app.excluded_page.title: AIAD stores no excluded page title (REQ-077).

Revision ID: 0017
Revises: 0016

The downgrade adds the column again, empty. Titles dropped by the upgrade do not come back.
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The inline CHECK on the column goes with it. Grants and RLS policies stay on the table.
    op.execute("ALTER TABLE app.excluded_page DROP COLUMN title")


def downgrade() -> None:
    # Same definition as 0013: nullable, with the inline CHECK.
    op.execute(
        "ALTER TABLE app.excluded_page"
        " ADD COLUMN title text CHECK (title <> '' AND length(title) <= 300)"
    )
