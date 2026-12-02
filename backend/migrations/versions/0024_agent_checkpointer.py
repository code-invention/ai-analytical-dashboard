"""LangGraph checkpointer tables in schema agent, owned by aiad_owner, with RLS on thread_id.

REQ-040, REQ-066, REQ-016; ADR-003, ADR-006. The DDL is copied from the migrations of the pinned
langgraph-checkpoint-postgres (3.2.1, MIT). The application never calls setup(): a library
upgrade needs a new Alembic migration, and a drift test compares both. checkpoint_migrations
lists the library versions 0 to 9 as applied, so a stray setup() would change nothing.
aiad_app has no access to checkpoint_migrations.

Revision ID: 0024
Revises: 0023
"""

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

# SQL is inline on purpose: a later code change must not alter what 0024 does.
_TABLES_SQL = (
    "CREATE TABLE agent.checkpoint_migrations (v integer PRIMARY KEY)",
    """
    CREATE TABLE agent.checkpoints (
      thread_id text NOT NULL,
      checkpoint_ns text NOT NULL DEFAULT '',
      checkpoint_id text NOT NULL,
      parent_checkpoint_id text,
      type text,
      checkpoint jsonb NOT NULL,
      metadata jsonb NOT NULL DEFAULT '{}',
      PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
    )
    """,
    """
    CREATE TABLE agent.checkpoint_blobs (
      thread_id text NOT NULL,
      checkpoint_ns text NOT NULL DEFAULT '',
      channel text NOT NULL,
      version text NOT NULL,
      type text NOT NULL,
      blob bytea,
      PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
    )
    """,
    """
    CREATE TABLE agent.checkpoint_writes (
      thread_id text NOT NULL,
      checkpoint_ns text NOT NULL DEFAULT '',
      checkpoint_id text NOT NULL,
      task_id text NOT NULL,
      idx integer NOT NULL,
      channel text NOT NULL,
      type text,
      blob bytea NOT NULL,
      task_path text NOT NULL DEFAULT '',
      PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
    )
    """,
    "CREATE INDEX checkpoints_thread_id_idx ON agent.checkpoints (thread_id)",
    "CREATE INDEX checkpoint_blobs_thread_id_idx ON agent.checkpoint_blobs (thread_id)",
    "CREATE INDEX checkpoint_writes_thread_id_idx ON agent.checkpoint_writes (thread_id)",
    "INSERT INTO agent.checkpoint_migrations (v) SELECT generate_series(0, 9)",
)
THREAD_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")
ALL_TABLES = (*THREAD_TABLES, "checkpoint_migrations")

# The thread_id is <tenant_id>:<user_id>:<session_id>. starts_with() instead of LIKE, so a "_"
# or "%" in an ID is no wildcard. An unset setting gives NULL, which matches no row.
_PREFIX = "(NULLIF(current_setting('app.tenant_id', true), '') || ':' ||"
_PREFIX += " NULLIF(current_setting('app.user_id', true), '') || ':')"
THREAD_PREDICATE = f"starts_with(thread_id, {_PREFIX})"


def upgrade() -> None:
    for statement in _TABLES_SQL:
        op.execute(statement)
    for table in ALL_TABLES:
        op.execute(f"REVOKE ALL ON agent.{table} FROM PUBLIC")
        op.execute(f"ALTER TABLE agent.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE agent.{table} FORCE ROW LEVEL SECURITY")
    for table in THREAD_TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON agent.{table} TO aiad_app")
        op.execute(
            f"CREATE POLICY thread_prefix ON agent.{table} FOR ALL TO aiad_app"
            f" USING ({THREAD_PREDICATE}) WITH CHECK ({THREAD_PREDICATE})"
        )
    # Bookkeeping of the library, no tenant data and no thread_id: aiad_app gets no grant and the
    # policy denies every row. The tenant setting in it keeps the isolation suite's policy check.
    op.execute("REVOKE ALL ON agent.checkpoint_migrations FROM aiad_app")
    op.execute(
        "CREATE POLICY deny_all ON agent.checkpoint_migrations FOR SELECT TO aiad_app"
        " USING (false AND current_setting('app.tenant_id', true) IS NOT NULL)"
    )


def downgrade() -> None:
    for table in ALL_TABLES:
        op.execute(f"DROP TABLE IF EXISTS agent.{table}")
