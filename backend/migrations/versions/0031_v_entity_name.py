"""Curated view v_entity_name: names of AIAD clients and projects, for resolve_entity.

REQ-038 (ADR-003, ADR-006). aiad_app and aiad_ai have no grant on core.client or core.project.
The view runs as aiad_curated_owner, so RLS of the core tables applies to that owner: Management
of the session tenant only. A client has no client_id; a project carries the ID of its
client. Only AIAD registry records (source = 'aiad') are listed; records synced from a source
system such as MOCO are left out. Projects of an inactive client are left out, like the client.

Revision ID: 0031
Revises: 0030
"""

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

_VIEW = """
CREATE VIEW curated.v_entity_name AS
SELECT c.tenant_id, 'client'::text AS kind, c.id, c.name, NULL::uuid AS client_id
FROM core.client c
WHERE c.active AND c.source = 'aiad'
UNION ALL
SELECT p.tenant_id, 'project'::text, p.id, p.name, p.client_id
FROM core.project p
LEFT JOIN core.client pc ON pc.tenant_id = p.tenant_id AND pc.id = p.client_id
WHERE p.source = 'aiad' AND (pc.id IS NULL OR pc.active)
"""


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_entity_name TO aiad_app, aiad_ai")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_entity_name")
