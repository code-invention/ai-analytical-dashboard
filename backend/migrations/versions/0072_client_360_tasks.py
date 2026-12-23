"""Client 360: the Asana tasks of the linked projects, and the names of the deal stages (AIAD-536).

`curated.v_client_360_tasks` has one row for each Asana project that links to a project of a
client, with the counts of its open, overdue and completed tasks. It reads `curated.v_work_item`
(migration 0069), so it has no task name and no person.

`curated.v_client_360_deal` showed the stage ID of HubSpot. It now shows the name of the stage,
and the ID only when the name is not stored (`core.deal.stage_label`, migration 0066).

Revision ID: 0072
Revises: 0071
"""

from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None

# View SQL is inline on purpose: a later code change must not alter what 0072 does.
_TASKS = """
CREATE VIEW curated.v_client_360_tasks AS
SELECT p.tenant_id, p.client_id, ap.id AS project_id, ap.name AS project_name,
       count(DISTINCT w.work_item_id) FILTER (WHERE NOT w.completed) AS open_tasks,
       count(DISTINCT w.work_item_id) FILTER (WHERE w.is_overdue) AS overdue_tasks,
       count(DISTINCT w.work_item_id) FILTER (WHERE w.completed) AS completed_tasks
FROM core.project p
JOIN core.source_ref r ON r.tenant_id = p.tenant_id AND r.entity_type = 'project'
  AND r.entity_id = p.id AND r.source = 'asana'
JOIN core.project ap ON ap.tenant_id = r.tenant_id AND ap.source = 'asana'
  AND ap.source_id = r.source_id
LEFT JOIN curated.v_work_item w ON w.tenant_id = ap.tenant_id AND w.project_id = ap.id
WHERE p.source = 'aiad' AND p.client_id IS NOT NULL
GROUP BY p.tenant_id, p.client_id, ap.id, ap.name
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_client_360_tasks IS 'One row per client and linked Asana project:"
    " the open, the overdue and the completed tasks of the project. An Asana project that links"
    " to two projects of one client is one row. A task of two linked projects is in the row of"
    " each project: do not add the rows for a total of the client, count distinct work_item_id"
    " of curated.v_work_item.'"
)


def _deal(stage: str) -> str:
    return f"""
CREATE OR REPLACE VIEW curated.v_client_360_deal AS
SELECT c.tenant_id, c.id AS client_id, d.id AS deal_id, d.name AS deal_name, {stage} AS stage,
       d.amount, d.currency, d.close_date
FROM core.client c
JOIN core.source_ref r ON r.tenant_id = c.tenant_id AND r.entity_type = 'client'
  AND r.entity_id = c.id AND r.source = 'hubspot'
JOIN core.company co ON co.tenant_id = r.tenant_id AND co.source = 'hubspot'
  AND co.source_id = r.source_id
JOIN core.deal d ON d.tenant_id = co.tenant_id AND d.company_id = co.id
WHERE c.source = 'aiad' AND c.active
  AND lower(coalesce(d.status, '')) NOT IN ('won', 'lost', 'closed')
  AND lower(coalesce(d.stage, '')) NOT IN ('closedwon', 'closedlost')
"""  # noqa: S608


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_TASKS)
    op.execute(_COMMENT)
    op.execute(_deal("COALESCE(d.stage_label, d.stage)"))
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_deal("d.stage"))
    op.execute("RESET ROLE")
    op.execute("DROP VIEW IF EXISTS curated.v_client_360_tasks")
