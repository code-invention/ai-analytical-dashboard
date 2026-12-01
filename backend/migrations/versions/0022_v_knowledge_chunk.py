"""Curated view v_knowledge_chunk: indexed chunks with their source link, for hybrid search.

REQ-022, REQ-066 (ADR-003, ADR-006). The view runs as aiad_curated_owner, so RLS of
core.document_chunk and core.document applies to that owner: Management of the session tenant
only. aiad_app and aiad_ai get SELECT from the default privileges of migration 0001.

Revision ID: 0022
Revises: 0021
"""

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

# The join to core.document gives the source link; a chunk without a document has no link.
# aiad_ai has no USAGE on schema public (REQ-067), so it cannot name the vector type or the
# <=> operator. The view owner can: the search sets app.query_embedding before it switches role,
# and the view computes the cosine distance. An unset setting gives a NULL distance.
_VIEW = """
CREATE VIEW curated.v_knowledge_chunk AS
SELECT c.tenant_id, c.source, c.source_id, c.chunk_index, c.content, c.embedding, c.tsv,
       c.client_id, c.project_id, c.doc_date, d.url AS source_url,
       c.embedding <=> CAST(NULLIF(current_setting('app.query_embedding', true), '') AS vector)
         AS distance
FROM core.document_chunk c
LEFT JOIN core.document d ON d.tenant_id = c.tenant_id AND d.id = c.document_id
"""


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_knowledge_chunk")
