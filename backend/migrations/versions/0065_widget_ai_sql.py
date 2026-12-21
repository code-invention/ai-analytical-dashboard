"""A widget on an AI query: its SQL in app.widget.ai_sql (REQ-037, REQ-043).

The widget spec holds only the marker `query.ai_query`. The SELECT of the model is in `ai_sql`,
and only the Apply of an approved AI proposal writes it. The check keeps the marker and the SQL
together: no row has one without the other.

Revision ID: 0065
Revises: 0064
"""

from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None

_T = "app.widget"


def upgrade() -> None:
    op.execute(f"ALTER TABLE {_T} ADD COLUMN IF NOT EXISTS ai_sql text")
    op.execute(f"ALTER TABLE {_T} DROP CONSTRAINT IF EXISTS widget_ai_sql_check")
    op.execute(
        f"ALTER TABLE {_T} ADD CONSTRAINT widget_ai_sql_check CHECK ("
        "(ai_sql IS NOT NULL) = (coalesce(spec #>> '{query,ai_query}', '') = 'true')"
        " AND (ai_sql IS NULL OR char_length(ai_sql) BETWEEN 1 AND 10000))"
    )
    op.execute(f"GRANT INSERT (ai_sql), UPDATE (ai_sql) ON {_T} TO aiad_app")


def downgrade() -> None:
    op.execute(f"REVOKE INSERT (ai_sql), UPDATE (ai_sql) ON {_T} FROM aiad_app")
    # The code of before cannot read a spec with the marker, so these widgets go.
    op.execute(f"DELETE FROM {_T} WHERE ai_sql IS NOT NULL")  # noqa: S608
    op.execute(f"ALTER TABLE {_T} DROP CONSTRAINT IF EXISTS widget_ai_sql_check")
    op.execute(f"ALTER TABLE {_T} DROP COLUMN IF EXISTS ai_sql")
