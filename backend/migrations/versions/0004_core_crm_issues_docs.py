"""raw.record and core tables for CRM, issues, documents, datasets and links with RLS.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# Parents first. Names are schema-qualified.
TABLES = (
    "raw.record",
    "core.company",
    "core.deal",
    "core.sprint",
    "core.issue",
    "core.issue_status_change",
    "core.document",
    "core.document_chunk",
    "core.dataset",
    "core.dataset_row",
    "core.source_ref",
    "core.link_suggestion",
)

# Policy SQL is inline on purpose: a later code change must not alter what 0004 does.
TENANT_MATCH = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')"
MANAGEMENT = "'management' = ANY(string_to_array(current_setting('app.roles', true), ','))"

_TENANT = "tenant_id text NOT NULL CHECK (tenant_id <> '') REFERENCES app.tenant (tenant_id)"
_SRC = "source text NOT NULL, source_id text NOT NULL"
_ID = "id uuid PRIMARY KEY DEFAULT gen_random_uuid()"


def _fk(col: str, parent: str) -> str:
    return f"FOREIGN KEY (tenant_id, {col}) REFERENCES core.{parent} (tenant_id, id)"


_TABLES_SQL = f"""
-- Raw payloads only for stored entities (REQ-077).
CREATE TABLE raw.record (
  {_ID}, {_TENANT}, {_SRC},
  entity text NOT NULL, payload jsonb NOT NULL, payload_hash text NOT NULL,
  synced_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, source, entity, source_id)
);
-- HubSpot: name and company only, no contact details (REQ-077).
CREATE TABLE core.company (
  {_ID}, {_TENANT}, {_SRC},
  name text NOT NULL, client_id uuid,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id), {_fk("client_id", "client")}
);
CREATE TABLE core.deal (
  {_ID}, {_TENANT}, {_SRC},
  company_id uuid, owner_id uuid, name text NOT NULL, pipeline text, stage text, status text,
  amount numeric(14, 2), currency text NOT NULL DEFAULT 'EUR', close_date date,
  UNIQUE (tenant_id, source, source_id), {_fk("company_id", "company")},
  {_fk("owner_id", "person")}
);
CREATE TABLE core.sprint (
  {_ID}, {_TENANT}, {_SRC},
  project_id uuid, name text NOT NULL, state text, start_date date, end_date date,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id), {_fk("project_id", "project")}
);
-- No summary or description: the text is indexed as document chunks (REQ-077).
CREATE TABLE core.issue (
  {_ID}, {_TENANT}, {_SRC},
  project_id uuid, sprint_id uuid, assignee_id uuid, issue_key text NOT NULL,
  issue_type text, status text NOT NULL, story_points numeric(6, 2),
  created_at timestamptz NOT NULL, resolved_at timestamptz,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id),
  {_fk("project_id", "project")}, {_fk("sprint_id", "sprint")}, {_fk("assignee_id", "person")}
);
CREATE TABLE core.issue_status_change (
  {_ID}, {_TENANT}, {_SRC},
  issue_id uuid NOT NULL, from_status text, to_status text NOT NULL,
  changed_at timestamptz NOT NULL,
  UNIQUE (tenant_id, source, source_id), {_fk("issue_id", "issue")}
);
CREATE TABLE core.document (
  {_ID}, {_TENANT}, {_SRC},
  title text NOT NULL, url text, client_id uuid, project_id uuid,
  last_edited_at timestamptz, content_hash text,
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, source, source_id),
  {_fk("client_id", "client")}, {_fk("project_id", "project")}
);
-- document_id is empty for chunks of issue text (REQ-021).
CREATE TABLE core.document_chunk (
  {_ID}, {_TENANT}, {_SRC},
  document_id uuid, chunk_index integer NOT NULL, content text NOT NULL,
  embedding vector(1536),
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
  client_id uuid, project_id uuid, doc_date date,
  UNIQUE (tenant_id, source, source_id),
  {_fk("document_id", "document")}, {_fk("client_id", "client")}, {_fk("project_id", "project")}
);
CREATE TABLE core.dataset (
  {_ID}, {_TENANT},
  name text NOT NULL, mapping jsonb NOT NULL DEFAULT '{{}}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id), UNIQUE (tenant_id, name)
);
CREATE TABLE core.dataset_row (
  {_ID}, {_TENANT},
  dataset_id uuid NOT NULL, row_number integer NOT NULL, data jsonb NOT NULL,
  UNIQUE (tenant_id, dataset_id, row_number), {_fk("dataset_id", "dataset")}
);
-- Links an AIAD record to a source record; entity_id is polymorphic, so it has no foreign key.
CREATE TABLE core.source_ref (
  {_ID}, {_TENANT}, {_SRC},
  entity_type text NOT NULL, entity_id uuid NOT NULL,
  UNIQUE (tenant_id, entity_type, entity_id, source, source_id)
);
CREATE TABLE core.link_suggestion (
  {_ID}, {_TENANT}, {_SRC},
  entity_type text NOT NULL, entity_id uuid NOT NULL,
  confidence numeric(4, 3) NOT NULL CHECK (confidence BETWEEN 0 AND 1), reason text NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected')),
  UNIQUE (tenant_id, entity_type, entity_id, source, source_id)
);
CREATE INDEX company_client_idx ON core.company (tenant_id, client_id);
CREATE INDEX deal_company_idx ON core.deal (tenant_id, company_id);
CREATE INDEX deal_owner_idx ON core.deal (tenant_id, owner_id);
CREATE INDEX sprint_project_idx ON core.sprint (tenant_id, project_id);
CREATE INDEX issue_project_idx ON core.issue (tenant_id, project_id);
CREATE INDEX issue_sprint_idx ON core.issue (tenant_id, sprint_id);
CREATE INDEX issue_assignee_idx ON core.issue (tenant_id, assignee_id);
CREATE INDEX issue_created_idx ON core.issue (tenant_id, created_at);
CREATE INDEX issue_status_change_issue_idx ON core.issue_status_change (tenant_id, issue_id);
CREATE INDEX issue_status_change_at_idx ON core.issue_status_change (tenant_id, changed_at);
CREATE INDEX document_client_idx ON core.document (tenant_id, client_id);
CREATE INDEX document_project_idx ON core.document (tenant_id, project_id);
CREATE INDEX document_chunk_document_idx ON core.document_chunk (tenant_id, document_id);
CREATE INDEX document_chunk_client_idx ON core.document_chunk (tenant_id, client_id);
CREATE INDEX document_chunk_project_idx ON core.document_chunk (tenant_id, project_id);
CREATE INDEX document_chunk_embedding_idx ON core.document_chunk
  USING hnsw (embedding vector_cosine_ops);
CREATE INDEX document_chunk_tsv_idx ON core.document_chunk USING gin (tsv);
CREATE INDEX source_ref_entity_idx ON core.source_ref (tenant_id, entity_type, entity_id);
CREATE INDEX link_suggestion_status_idx ON core.link_suggestion (tenant_id, status);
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
    # Normally a no-op: deploy/db-init/01-roles.sh creates it, because aiad_owner cannot.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
    # The worker writes embeddings and the curated views read them; both need the vector type.
    op.execute("GRANT USAGE ON SCHEMA public TO aiad_worker, aiad_curated_owner")
    op.execute(_TABLES_SQL)
    for table in TABLES:
        for statement in _policies(table):
            op.execute(statement)


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table}")
    op.execute("REVOKE USAGE ON SCHEMA public FROM aiad_worker, aiad_curated_owner")
