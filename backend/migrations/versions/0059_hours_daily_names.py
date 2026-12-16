"""Hours per day with names, named drill-down records, Management Overview without ratio.

Tech Lead, 2026-12-15 (REQ-019, REQ-027, REQ-028, REQ-029).

`curated.v_hours_daily` has one row per day and dimension value, so a date filter counts the
selected days only (`v_billable_ratio` has one row per month). It carries the name of the value
(person, team, client, project), so a widget shows names, not IDs. A person in no team gives a
team row without ID, so no hours are missing from the team rows. A person in several teams
counts in each of these teams: the team rows can then sum to more than the total.

`curated.v_drill_time_entry` gets the names of the person, the project and the teams of each
time entry. The new columns are last, so CREATE OR REPLACE VIEW works.

Both views run as aiad_curated_owner, so the RLS of the core tables applies to that owner:
Management of the session tenant only. aiad_app and aiad_ai get SELECT only.

The prebuilt Management Overview of each tenant loses its billable ratio widgets and gets the
layout of `management_overview.json`. Only the dashboards of the system owner change. SQL is
inline on purpose: a later code change must not alter what 0059 does.

Revision ID: 0059
Revises: 0058
"""

from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None

_SUMS = "sum(h.booked_hours) AS booked_hours, sum(h.billable_hours) AS billable_hours"
_HOURS_DAILY = f"""
CREATE VIEW curated.v_hours_daily AS
SELECT h.tenant_id, h.day, 'person'::text AS dimension, h.person_id AS dimension_id,
       max(pe.name) AS dimension_name, {_SUMS}
FROM curated.agg_hours_daily h
LEFT JOIN core.person pe ON pe.tenant_id = h.tenant_id AND pe.id = h.person_id
GROUP BY h.tenant_id, h.day, h.person_id
UNION ALL
SELECT h.tenant_id, h.day, 'team', tm.team_id, max(t.name), {_SUMS}
FROM curated.agg_hours_daily h
LEFT JOIN core.team_member tm ON tm.tenant_id = h.tenant_id AND tm.person_id = h.person_id
LEFT JOIN core.team t ON t.tenant_id = tm.tenant_id AND t.id = tm.team_id
GROUP BY h.tenant_id, h.day, tm.team_id
UNION ALL
SELECT h.tenant_id, h.day, 'client', p.client_id, max(c.name), {_SUMS}
FROM curated.agg_hours_daily h
JOIN core.project p ON p.tenant_id = h.tenant_id AND p.id = h.project_id
  AND p.client_id IS NOT NULL
LEFT JOIN core.client c ON c.tenant_id = p.tenant_id AND c.id = p.client_id
GROUP BY h.tenant_id, h.day, p.client_id
UNION ALL
SELECT h.tenant_id, h.day, 'project', h.project_id, max(p.name), {_SUMS}
FROM curated.agg_hours_daily h
LEFT JOIN core.project p ON p.tenant_id = h.tenant_id AND p.id = h.project_id
GROUP BY h.tenant_id, h.day, h.project_id
"""  # noqa: S608

# The view of migration 0050; the name columns of 0059 follow it.
_DRILL_COLUMNS = """
SELECT te.tenant_id, te.id AS entry_id, te.entry_date,
       date_trunc('month', te.entry_date)::date AS period_month, te.hours, te.billable,
       te.person_id, te.project_id, p.client_id,
       coalesce((SELECT array_agg(tm.team_id) FROM core.team_member tm
                 WHERE tm.tenant_id = te.tenant_id AND tm.person_id = te.person_id),
                '{}'::uuid[]) AS team_ids"""
_DRILL_FROM = """
FROM core.time_entry te
JOIN core.project p ON p.tenant_id = te.tenant_id AND p.id = te.project_id
"""
_DRILL_NAMES = """,
       pe.name AS person_name, p.name AS project_name,
       coalesce((SELECT string_agg(t.name, ', ' ORDER BY t.name) FROM core.team_member tm
                 JOIN core.team t ON t.tenant_id = tm.tenant_id AND t.id = tm.team_id
                 WHERE tm.tenant_id = te.tenant_id AND tm.person_id = te.person_id),
                'No team') AS team_names"""
# LEFT JOIN: a record must not leave the list, or the records no longer sum to the KPI.
_DRILL_PERSON = "LEFT JOIN core.person pe ON pe.tenant_id = te.tenant_id AND pe.id = te.person_id\n"

# The prebuilt dashboards of a tenant belong to its system user (migration 0041).
_PREBUILT = """
  w.dashboard_id = d.id AND w.tenant_id = d.tenant_id
  AND o.tenant_id = d.tenant_id AND o.user_id = d.owner_id
  AND o.entra_object_id = 'system:prebuilt-dashboards' AND d.title = 'Management Overview'
"""
_DROP_RATIO = f"""
DELETE FROM app.widget w USING app.dashboard d, app.user_account o
WHERE {_PREBUILT} AND w.spec->'query'->>'metric' = 'billable_ratio'
"""  # noqa: S608
_LAYOUT = f"""
UPDATE app.widget w
SET x = v.x, y = v.y, updated_at = now(),
    spec = jsonb_set(w.spec, '{{layout}}', jsonb_build_object('w', v.w, 'h', v.h))
FROM app.dashboard d, app.user_account o, (VALUES
  ('Hours', 0, 0, 6, 2),
  ('Deals, all stages', 6, 0, 6, 2),
  ('Hours per team', 0, 2, 12, 5),
  ('Hours per person', 0, 7, 12, 5),
  ('Delivery health', 0, 12, 12, 3)) AS v(title, x, y, w, h)
WHERE {_PREBUILT} AND w.spec->>'title' = v.title
"""  # noqa: S608


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute(_HOURS_DAILY)
    op.execute(
        "CREATE OR REPLACE VIEW curated.v_drill_time_entry AS "
        + _DRILL_COLUMNS
        + _DRILL_NAMES
        + _DRILL_FROM
        + _DRILL_PERSON
    )
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_hours_daily TO aiad_app, aiad_ai")
    op.execute(_DROP_RATIO)
    op.execute(_LAYOUT)


def downgrade() -> None:
    # The widgets that the upgrade deleted do not come back.
    op.execute("DROP VIEW IF EXISTS curated.v_hours_daily")
    # CREATE OR REPLACE VIEW cannot drop a column, so the view is rebuilt.
    op.execute("DROP VIEW curated.v_drill_time_entry")
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    op.execute("CREATE VIEW curated.v_drill_time_entry AS " + _DRILL_COLUMNS + _DRILL_FROM)
    op.execute("RESET ROLE")
    op.execute("GRANT SELECT ON curated.v_drill_time_entry TO aiad_app, aiad_ai")
