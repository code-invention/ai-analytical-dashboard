"""core.work_item and core.work_item_project: tasks of a work tool, with RLS (AIAD-532, REQ-098).

An Asana task goes here and not to core.issue: the Jira figures read every row of core.issue
without a source filter. A work item holds no name, no text and no person (REQ-077): only its
kind, its completion and its dates. One work item can be in several projects, so the projects
are a link table. The reconcile deletes a link with its work item or its project, as it does for
every table that refers to a deleted row (`delete_core_rows`).

The upgrade also fills both tables from the Asana tasks that are already in raw.record. The
incremental sync reads a task again only when the task changes, so without this step a task
that a tenant synced before 0068 would have no work item.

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


# The rules of `map_asana` (connectors/asana/core_mapping.py) on the stored task records: a
# subtype that is no text gives NULL, `completed` is true only for the JSON value true, and a
# time needs the ISO form with a zone. Each cast runs only on a value that the type accepts,
# so a bad value gives NULL and cannot stop the migration.
_ISO_TIME = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}(:?\d{2})?)$"
_ISO_DAY = r"^\d{4}-\d{2}-\d{2}$"


def _parsed(field: str, pattern: str, kind: str) -> str:
    value = f"(r.payload ->> '{field}')"
    valid = f"{value} ~ '{pattern}' AND pg_input_is_valid({value}, '{kind}')"
    return f"CASE WHEN {valid} THEN CAST({value} AS {kind}) END"


BACKFILL = (
    f"""
INSERT INTO core.work_item
  (tenant_id, source, source_id, kind, completed, completed_at, created_at, due_date)
SELECT r.tenant_id, r.source, r.source_id,
       CASE WHEN jsonb_typeof(r.payload -> 'resource_subtype') = 'string'
            THEN r.payload ->> 'resource_subtype' END,
       COALESCE(r.payload -> 'completed' = CAST('true' AS jsonb), false),
       {_parsed("completed_at", _ISO_TIME, "timestamptz")},
       {_parsed("created_at", _ISO_TIME, "timestamptz")},
       {_parsed("due_on", _ISO_DAY, "date")}
FROM raw.record r
WHERE r.source = 'asana' AND r.entity = 'task'
ON CONFLICT (tenant_id, source, source_id) DO NOTHING
""",  # noqa: S608
    # One link for each project ID of the record that is a text and that is in core.
    """
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
SELECT w.tenant_id, w.id, p.id
FROM raw.record r
CROSS JOIN LATERAL jsonb_array_elements(
  CASE WHEN jsonb_typeof(r.payload -> 'project_gids') = 'array'
       THEN r.payload -> 'project_gids' ELSE CAST('[]' AS jsonb) END) AS g(gid)
JOIN core.work_item w
  ON w.tenant_id = r.tenant_id AND w.source = r.source AND w.source_id = r.source_id
JOIN core.project p
  ON p.tenant_id = r.tenant_id AND p.source = r.source AND p.source_id = g.gid #>> '{}'
WHERE r.source = 'asana' AND r.entity = 'task' AND jsonb_typeof(g.gid) = 'string'
ON CONFLICT DO NOTHING
""",
)


def upgrade() -> None:
    op.execute(_TABLES_SQL)
    for table in TABLES:
        for statement in _policies(table):
            op.execute(statement)
    for statement in BACKFILL:
        op.execute(statement)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table}")
