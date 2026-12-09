"""Project overview, success criteria and business value (AIAD-398, REQ-005, REQ-030, REQ-077).

core.project gets three `text NULL` columns. The sync cuts each to 2,000 characters; the
database has no length limit. The TeamOS view gets the three columns. The downgrade restores
the exact 0043 view and drops the columns.

Revision ID: 0044
Revises: 0043
"""

from alembic import op

revision = "0044"
down_revision = "0043"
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
       tp.overview, tp.success_criteria, tp.business_value
{_BASE}"""

_OLD = f"""
SELECT c.tenant_id, c.id AS client_id, tp.id AS project_id, tp.name AS project_name,
       tp.status, d.url, d.last_edited_at, tp.start_date, tp.links
{_BASE}"""


def _replace(select: str) -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute("DROP VIEW IF EXISTS curated.v_client_360_teamos")
    op.execute(f"CREATE VIEW curated.v_client_360_teamos AS {select}")
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_client_360_teamos TO aiad_app, aiad_ai")


def upgrade() -> None:
    for column in ("overview", "success_criteria", "business_value"):
        op.execute(f"ALTER TABLE core.project ADD COLUMN IF NOT EXISTS {column} text")
    _replace(_NEW)


def downgrade() -> None:
    _replace(_OLD)
    for column in ("overview", "success_criteria", "business_value"):
        op.execute(f"ALTER TABLE core.project DROP COLUMN IF EXISTS {column}")
