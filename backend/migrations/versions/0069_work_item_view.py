"""The view curated.v_work_item: one row per work item and project (AIAD-533, REQ-019, REQ-028).

The task metrics of the widget compiler read it: they count the open, the overdue and the
completed Asana tasks, for all tasks or for each project. A task of two projects has two rows,
so it counts in each project. The metrics count distinct work items, so a total counts it once.
A task without a project in core has one row without a project. The drill-down reads the same
rows. The view runs as aiad_curated_owner, so RLS of the core tables applies to that owner:
Management of the session tenant only. aiad_app and aiad_ai get SELECT from the default
privileges of migration 0001.

The view holds no task name and no person: core.work_item has none (REQ-077, REQ-098).

Revision ID: 0069
Revises: 0068
"""

from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None

# View SQL is inline on purpose: a later code change must not alter what 0069 does.
# Today is the day in Berlin, as in curated.v_drill_issue (migration 0050).
# core.work_item can hold the tasks of a later source: the view and its metrics are Asana only.
_VIEW = """
CREATE VIEW curated.v_work_item AS
SELECT w.tenant_id, w.id AS work_item_id, w.kind, w.completed, w.completed_at, w.created_at,
       w.due_date,
       COALESCE(NOT w.completed AND w.due_date < (now() AT TIME ZONE 'Europe/Berlin')::date,
                false) AS is_overdue,
       p.id AS project_id, p.name AS project_name, p.client_id
FROM core.work_item w
LEFT JOIN core.work_item_project l ON l.tenant_id = w.tenant_id AND l.work_item_id = w.id
LEFT JOIN core.project p ON p.tenant_id = l.tenant_id AND p.id = l.project_id
WHERE w.source = 'asana'
"""

_COMMENT = (
    "COMMENT ON VIEW curated.v_work_item IS 'One row per Asana task and project. A task of two"
    " projects has two rows: count distinct work_item_id for a total. completed: the task is"
    " done. is_overdue: the task is open and its due date is before today. kind: the Asana"
    " subtype (default_task, milestone or approval). The view has no task name and no person.'"
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_VIEW)
    op.execute(_COMMENT)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_work_item")
