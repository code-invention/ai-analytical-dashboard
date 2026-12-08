"""Let the API move a waiting job to now (AIAD-372, REQ-092).

The Admin "Start now" moves `run_after` of a queued backfill. The API role gets UPDATE on
that one column, and only for a queued backfill job of its own tenant, and only to a time that
is not in the future. The scheduler and the quota code are not touched.

Revision ID: 0038
Revises: 0037
"""

from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None

_TENANT = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"


def upgrade() -> None:
    op.execute("GRANT UPDATE (run_after) ON app.job TO aiad_app")
    op.execute(
        f"CREATE POLICY app_requeue ON app.job FOR UPDATE TO aiad_app"
        f" USING ({_TENANT} AND status = 'queued' AND kind = 'sync.backfill')"
        f" WITH CHECK ({_TENANT} AND status = 'queued' AND run_after <= now())"
    )


def downgrade() -> None:
    op.execute("DROP POLICY app_requeue ON app.job")
    op.execute("REVOKE UPDATE (run_after) ON app.job FROM aiad_app")
