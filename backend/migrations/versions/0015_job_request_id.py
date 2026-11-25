"""Request ID on app.job, so the worker logs the ID of the request that queued a job (REQ-070).

Revision ID: 0015
Revises: 0013
"""

from alembic import op

revision = "0015"
# Set at merge-in: becomes "0014" once AIAD-140 (0014) is on development.
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE app.job ADD COLUMN request_id text"
        " CONSTRAINT job_request_id_check CHECK (request_id ~ '^[A-Za-z0-9._-]{1,64}$')"
    )
    # aiad_app inserts by column list (0010); the worker already has table-wide INSERT.
    op.execute("GRANT INSERT (request_id) ON app.job TO aiad_app")


def downgrade() -> None:
    op.execute("ALTER TABLE app.job DROP COLUMN IF EXISTS request_id")
