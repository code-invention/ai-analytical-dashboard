"""core.work_item and core.work_item_project: tasks of a work tool, with RLS (AIAD-532, REQ-098).

An Asana task goes here and not to core.issue: the Jira figures read every row of core.issue
without a source filter. A work item holds no name, no text and no person (REQ-077): only its
kind, its completion and its dates. One work item can be in several projects, so the projects
are a link table. The reconcile deletes a link with its work item or its project, as it does for
every table that refers to a deleted row (`delete_core_rows`).

Revision ID: 0068
Revises: 0067
"""

from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None

TABLES = ("core.work_item", "core.work_item_project")

# Policy SQL is inline on purpose: a later code change must not alter what 0068 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"
_TENANT = "tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id)"

_TABLES_SQL = f"""
CREATE TABLE core.work_item (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(), {_TENANT},
  source text NOT NULL, source_id text NOT NULL,
  kind text, completed boolean NOT NULL DEFAULT false, completed_at timestamptz,
  created_at timestamptz, due_date date,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id)
);
CREATE TABLE core.work_item_project (
  {_TENANT}, work_item_id uuid NOT NULL, project_id uuid NOT NULL,
  PRIMARY KEY (tenant_id, work_item_id, project_id),
  FOREIGN KEY (tenant_id, work_item_id) REFERENCES core.work_item (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id) REFERENCES core.project (tenant_id, id)
);
CREATE INDEX work_item_project_project_idx ON core.work_item_project (tenant_id, project_id);
"""


def _policies(table: str) -> list[str]:
    def worker(command: str, clause: str) -> str:
        name = command.lower()
        return f"CREATE POLICY worker_{name} ON {table} FOR {command} TO aiad_worker {clause}"

    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY tenant_management_read ON {table} FOR SELECT "
        f"TO aiad_curated_owner USING ({TENANT_MATCH} AND {MANAGEMENT})",
        worker("SELECT", f"USING ({TENANT_MATCH})"),
        worker("INSERT", f"WITH CHECK ({TENANT_MATCH})"),
        worker("UPDATE", f"USING ({TENANT_MATCH}) WITH CHECK ({TENANT_MATCH})"),
        worker("DELETE", f"USING ({TENANT_MATCH})"),
    ]


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        for statement in _policies(table):
            op.execute(statement)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table}")
