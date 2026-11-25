"""Transactional outbox app.outbox_event (PRD A.1, ADR-007, architecture 3.2).

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

# Policy SQL is inline on purpose: a later code change must not alter what this migration does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"

_TABLE_SQL = """
CREATE TABLE app.outbox_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id),
  event_id uuid NOT NULL,
  source text NOT NULL CHECK (source <> ''),
  entity text NOT NULL CHECK (entity <> ''),
  entity_id text NOT NULL CHECK (entity_id <> ''),
  action text NOT NULL CHECK (action IN ('created', 'updated', 'deleted')),
  occurred_at timestamptz NOT NULL,
  schema_version integer NOT NULL CHECK (schema_version > 0),
  dispatched_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- event_id makes a duplicate publish a no-op.
CREATE UNIQUE INDEX outbox_event_id_idx ON app.outbox_event (tenant_id, event_id);
CREATE INDEX outbox_event_pending_idx ON app.outbox_event (tenant_id, created_at)
  WHERE dispatched_at IS NULL;
"""

_INSERT_COLUMNS = (
    "tenant_id, event_id, source, entity, entity_id, action, occurred_at, schema_version"
)


def upgrade() -> None:
    op.execute(_TABLE_SQL)
    op.execute("ALTER TABLE app.outbox_event ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app.outbox_event FORCE ROW LEVEL SECURITY")
    # No FOR ALL policy (review finding 1, PR #5): one policy per command.
    op.execute("REVOKE ALL ON app.outbox_event FROM aiad_app")
    for role in ("aiad_app", "aiad_worker"):
        short = role.removeprefix("aiad_")
        op.execute(f"GRANT SELECT ON app.outbox_event TO {role}")
        op.execute(f"GRANT INSERT ({_INSERT_COLUMNS}) ON app.outbox_event TO {role}")
        op.execute(
            f"CREATE POLICY {short}_select ON app.outbox_event "
            f"FOR SELECT TO {role} USING ({TENANT_MATCH})"
        )
        op.execute(
            f"CREATE POLICY {short}_insert ON app.outbox_event "
            f"FOR INSERT TO {role} WITH CHECK ({TENANT_MATCH})"
        )
    # The dispatcher works one tenant at a time and only marks events as dispatched.
    op.execute("GRANT UPDATE (dispatched_at) ON app.outbox_event TO aiad_worker")
    op.execute(
        f"CREATE POLICY worker_update ON app.outbox_event FOR UPDATE TO aiad_worker "
        f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS app.outbox_event")
