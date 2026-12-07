"""Curated view v_entity_name: add person names and an active flag, for resolve_entity.

REQ-038 (ADR-003, ADR-006). A third branch lists core.person (ID and name only, no email or
role), so the chat can map a person name to the ID that the `person` filter of get_metric takes.
The view runs as aiad_curated_owner, so the RLS of core.person applies: Management of the
session tenant only. Active and inactive persons are listed; an inactive person keeps hours
inside the 24-month window. The new column `active` is last, so CREATE OR REPLACE VIEW works.

Revision ID: 0036
Revises: 0035
"""

from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

_UPGRADE_VIEW = """
CREATE OR REPLACE VIEW curated.v_entity_name AS
SELECT c.tenant_id, 'client'::text AS kind, c.id, c.name, NULL::uuid AS client_id,
       true AS active
FROM core.client c
WHERE c.active AND c.source = 'aiad'
UNION ALL
SELECT p.tenant_id, 'project'::text, p.id, p.name, p.client_id, true
FROM core.project p
LEFT JOIN core.client pc ON pc.tenant_id = p.tenant_id AND pc.id = p.client_id
WHERE p.source = 'aiad' AND (pc.id IS NULL OR pc.active)
UNION ALL
SELECT pe.tenant_id, 'person'::text, pe.id, pe.name, NULL::uuid, pe.active
FROM core.person pe
"""

# The view of 0031, without the person branch and the active column.
_DOWNGRADE_VIEW = """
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
    op.execute(_UPGRADE_VIEW)
    op.execute("RESET ROLE")


def downgrade() -> None:
    # CREATE OR REPLACE VIEW cannot drop a column, so the view is rebuilt.
    op.execute("DROP VIEW curated.v_entity_name")
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_DOWNGRADE_VIEW)
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_entity_name TO aiad_app, aiad_ai")
