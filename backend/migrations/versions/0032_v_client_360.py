"""Curated views v_client_360_*: confirmed source links of an AIAD client, for Client 360.

REQ-030, REQ-017 (ADR-003). Every view starts at the AIAD registry (source = 'aiad') and follows
core.source_ref only, so an unconfirmed suggestion never reaches a view. The views run as
aiad_curated_owner, so RLS of the core tables applies to that owner: Management of the session
tenant only. A source without a link has no row; the API turns that into "no_linked_record".
Hours come from MOCO time entries through the link of an AIAD project to a MOCO project (OQ-46).
Jira and MOCO links are per AIAD project; HubSpot and TeamOS ("notion") links are per client.

Revision ID: 0032
Revises: 0031
"""

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

_VIEWS = {
    # One row per confirmed link of a client or of one of its projects (entity_type), with the
    # name of the linked source record.
    "v_client_360_link": """
SELECT c.tenant_id, c.id AS client_id, 'client'::text AS entity_type, r.source, r.source_id,
       coalesce(sc.name, sco.name) AS link_name
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id
LEFT JOIN core.client sc ON sc.tenant_id = r.tenant_id AND sc.source = r.source
  AND sc.source_id = r.source_id
LEFT JOIN core.company sco ON sco.tenant_id = r.tenant_id AND sco.source = r.source
  AND sco.source_id = r.source_id
WHERE c.source = 'aiad' AND c.active
UNION ALL
SELECT p.tenant_id, p.client_id, 'project'::text AS entity_type, r.source, r.source_id, sp.name
FROM core.project p
JOIN core.client c ON c.tenant_id = p.tenant_id AND c.id = p.client_id
  AND c.source = 'aiad' AND c.active
JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
  AND r.entity_id = p.id
LEFT JOIN core.project sp ON sp.tenant_id = r.tenant_id AND sp.source = r.source
  AND sp.source_id = r.source_id
WHERE p.source = 'aiad'
""",
    # Hours per person and day on the MOCO projects linked to the projects of the client.
    "v_client_360_hours": """
SELECT p.tenant_id, p.client_id, te.person_id, pe.name AS person_name, te.entry_date,
       sum(te.hours) AS hours
FROM core.project p
JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
  AND r.entity_id = p.id AND r.source = 'moco'
JOIN core.project mp ON mp.tenant_id = r.tenant_id AND mp.source = 'moco'
  AND mp.source_id = r.source_id
JOIN core.time_entry te ON te.tenant_id = mp.tenant_id AND te.project_id = mp.id
JOIN core.person pe ON pe.tenant_id = te.tenant_id AND pe.id = te.person_id
WHERE p.source = 'aiad' AND p.client_id IS NOT NULL
GROUP BY p.tenant_id, p.client_id, te.person_id, pe.name, te.entry_date
""",
    # Open deals of the HubSpot companies linked to the client. The HubSpot sync stores the stage,
    # not a status, so a deal is open unless its status or stage says won, lost or closed.
    # Limit: a closed deal in a custom HubSpot pipeline has another stage ID and counts as open.
    "v_client_360_deal": """
SELECT c.tenant_id, c.id AS client_id, d.id AS deal_id, d.name AS deal_name, d.stage, d.amount,
       d.currency, d.close_date
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id AND r.source = 'hubspot'
JOIN core.company co ON co.tenant_id = r.tenant_id AND co.source = 'hubspot'
  AND co.source_id = r.source_id
JOIN core.deal d ON d.tenant_id = co.tenant_id AND d.company_id = co.id
WHERE c.source = 'aiad' AND c.active
  AND lower(coalesce(d.status, '')) NOT IN ('won', 'lost', 'closed')
  AND lower(coalesce(d.stage, '')) NOT IN ('closedwon', 'closedlost')
""",
    # Delivery health of the Jira projects linked to the projects of the client.
    "v_client_360_delivery": """
SELECT p.tenant_id, p.client_id, jp.id AS project_id, jp.name AS project_name, h.as_of_day,
       h.open_issues, h.overdue_issues, h.overdue_share, h.sprint_completion, h.open_bugs
FROM core.project p
JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
  AND r.entity_id = p.id AND r.source = 'jira'
JOIN core.project jp ON jp.tenant_id = r.tenant_id AND jp.source = 'jira'
  AND jp.source_id = r.source_id
JOIN curated.v_delivery_health h ON h.tenant_id = jp.tenant_id AND h.project_id = jp.id
WHERE p.source = 'aiad' AND p.client_id IS NOT NULL
""",
    # Pages of the TeamOS client record linked to the client (title and link only, REQ-077).
    "v_client_360_teamos": """
SELECT c.tenant_id, c.id AS client_id, d.title, d.url, d.last_edited_at
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id AND r.source = 'notion'
JOIN core.client tc ON tc.tenant_id = r.tenant_id AND tc.source = 'notion'
  AND tc.source_id = r.source_id
JOIN core.document d ON d.tenant_id = tc.tenant_id AND d.client_id = tc.id
WHERE c.source = 'aiad' AND c.active
""",
}


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    for name, select in _VIEWS.items():
        op.execute(f"CREATE VIEW curated.{name} AS {select}")
    op.execute("RESET ROLE")
    names = ", ".join(f"curated.{name}" for name in _VIEWS)
    op.execute(f"GRANT SELECT ON {names} TO aiad_app, aiad_ai")


def downgrade() -> None:
    for name in reversed(_VIEWS):
        op.execute(f"DROP VIEW IF EXISTS curated.{name}")
