"""Client 360 TeamOS card lists the TeamOS projects of the client (AIAD-396, REQ-030).

A TeamOS project row is a client engagement. Its Client property gives core.project.client_id
(TeamOS client). The old view joined documents by client_id, but a project page document has
only project_id, so the card stayed empty. The new view starts at the AIAD client, follows the
confirmed notion link to the TeamOS client and lists its projects, with the page URL and the
last edit date when a page document exists. No data moves.

Revision ID: 0039
Revises: 0038
"""

from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None

_NEW = """
SELECT c.tenant_id, c.id AS client_id, tp.id AS project_id, tp.name AS project_name,
       tp.status, d.url, d.last_edited_at
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id AND r.source = 'notion'
JOIN core.client tc ON tc.tenant_id = r.tenant_id AND tc.source = 'notion'
  AND tc.source_id = r.source_id
JOIN core.project tp ON tp.tenant_id = tc.tenant_id AND tp.source = 'notion'
  AND tp.client_id = tc.id
LEFT JOIN core.document d ON d.tenant_id = tp.tenant_id AND d.project_id = tp.id
WHERE c.source = 'aiad' AND c.active
"""

# The 0032 definition, restored by the downgrade.
_OLD = """
SELECT c.tenant_id, c.id AS client_id, d.title, d.url, d.last_edited_at
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id AND r.source = 'notion'
JOIN core.client tc ON tc.tenant_id = r.tenant_id AND tc.source = 'notion'
  AND tc.source_id = r.source_id
JOIN core.document d ON d.tenant_id = tc.tenant_id AND d.client_id = tc.id
WHERE c.source = 'aiad' AND c.active
"""


def _replace(select: str) -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute("DROP VIEW IF EXISTS curated.v_client_360_teamos")
    op.execute(f"CREATE VIEW curated.v_client_360_teamos AS {select}")
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_client_360_teamos TO aiad_app, aiad_ai")


def upgrade() -> None:
    _replace(_NEW)


def downgrade() -> None:
    _replace(_OLD)
