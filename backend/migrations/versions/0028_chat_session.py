"""Chat sessions, private to their owner (REQ-040, REQ-035).

The questions and answers live in the agent checkpointer tables (0024); this table is the
session list and the ownership record.

Revision ID: 0028
Revises: 0026
"""

from alembic import op

revision = "0028"
down_revision = "0026"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what 0028 does.
OWN = (
    "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
    " AND string_to_array(current_setting('app.roles', true), ',') && ARRAY['management']"
    " AND owner_id::text = NULLIF(current_setting('app.user_id', true), '')"
)


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE app.chat_session (
          id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
          tenant_id text NOT NULL CHECK (tenant_id <> ''),
          owner_id uuid NOT NULL,
          title text NOT NULL DEFAULT '' CHECK (length(title) <= 200),
          created_at timestamptz NOT NULL DEFAULT now(),
          updated_at timestamptz NOT NULL DEFAULT now(),
          FOREIGN KEY (tenant_id, owner_id) REFERENCES app.user_account (tenant_id, user_id)
            ON DELETE CASCADE
        )
        """
    )
    op.execute("CREATE INDEX chat_session_owner_idx ON app.chat_session (tenant_id, owner_id)")
    op.execute("ALTER TABLE app.chat_session ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.chat_session FORCE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON app.chat_session FROM aiad_app, aiad_worker, aiad_ai")
    op.execute("GRANT SELECT, DELETE ON app.chat_session TO aiad_app")
    op.execute("GRANT INSERT (tenant_id, owner_id) ON app.chat_session TO aiad_app")
    op.execute("GRANT UPDATE (title, updated_at) ON app.chat_session TO aiad_app")
    for action, clause in (
        ("SELECT", f"USING ({OWN})"),
        ("INSERT", f"WITH CHECK ({OWN})"),
        ("UPDATE", f"USING ({OWN}) WITH CHECK ({OWN})"),
        ("DELETE", f"USING ({OWN})"),
    ):
        op.execute(
            f"CREATE POLICY owner_{action.lower()} ON app.chat_session FOR {action}"
            f" TO aiad_app {clause}"
        )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.chat_session")
