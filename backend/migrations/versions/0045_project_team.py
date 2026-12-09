"""Team table of a TeamOS project on the Client 360 view (AIAD-399, REQ-005, REQ-030, REQ-077).

core.project gets `team jsonb` (a list of {role, name, responsibilities}; never the contact
email). The sync cuts it to 100 rows of 200 characters per cell; the database has no limit.
The TeamOS view gets the column. The downgrade restores the exact 0044 view and drops the column.

Revision ID: 0045
Revises: 0044
"""

from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

_BASE = """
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

_NEW = f"""
SELECT c.tenant_id, c.id AS client_id, tp.id AS project_id, tp.name AS project_name,
       tp.status, d.url, d.last_edited_at, tp.start_date, tp.links,
       tp.overview, tp.success_criteria, tp.business_value, tp.team
{_BASE}"""

_OLD = f"""
SELECT c.tenant_id, c.id AS client_id, tp.id AS project_id, tp.name AS project_name,
       tp.status, d.url, d.last_edited_at, tp.start_date, tp.links,
       tp.overview, tp.success_criteria, tp.business_value
{_BASE}"""


def _replace(select: str) -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute("DROP VIEW IF EXISTS curated.v_client_360_teamos")
    op.execute(f"CREATE VIEW curated.v_client_360_teamos AS {select}")
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_client_360_teamos TO aiad_app, aiad_ai")


def upgrade() -> None:
    op.execute("ALTER TABLE core.project ADD COLUMN IF NOT EXISTS team jsonb")
    _replace(_NEW)


def downgrade() -> None:
    _replace(_OLD)
    op.execute("ALTER TABLE core.project DROP COLUMN IF EXISTS team")
