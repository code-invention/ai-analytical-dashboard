"""Views for absence days and for the projects of a source (AIAD-534, REQ-019, REQ-028).

`curated.v_absence_day` has one row per person and day of absence, with the names of the person
and of the teams. Two absences on one day count as one day. `curated.v_absence_daily` has the
shape of `curated.v_hours_daily` (migration 0059): one row per day and dimension value, for the
dimensions person and team, so the period rules of the widget compiler apply to it. A person in
no team gives a team row without ID. A person in several teams counts in each of these teams.

`curated.v_source_project` has one row per project of a source, with the names of its status
and its client. The key of a status is a UUID made from its text, because the drill-down API
takes a UUID (as the stage key of `curated.v_deal`, migration 0067).

The views run as aiad_curated_owner, so RLS of the core tables applies to that owner:
Management of the session tenant only. aiad_app and aiad_ai get SELECT from the default
privileges of migration 0001. The chat tools refuse the two absence views in code
(`agent/sql_guard.py`).

The absence views hold dates only: core.absence has no absence type (REQ-077).

Revision ID: 0070
Revises: 0069
"""

from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None

# View SQL is inline on purpose: a later code change must not alter what 0070 does.
# A MOCO absence is one day. The series has a limit, so a wrong end date cannot make a row
# for each day of many years.
_ABSENCE_DAY = """
CREATE VIEW curated.v_absence_day AS
SELECT a.tenant_id, d::date AS day, a.person_id, max(pe.name) AS person_name,
       coalesce((SELECT array_agg(tm.team_id) FROM core.team_member tm
                 WHERE tm.tenant_id = a.tenant_id AND tm.person_id = a.person_id),
                '{}'::uuid[]) AS team_ids,
       coalesce((SELECT string_agg(t.name, ', ' ORDER BY t.name) FROM core.team_member tm
                 JOIN core.team t ON t.tenant_id = tm.tenant_id AND t.id = tm.team_id
                 WHERE tm.tenant_id = a.tenant_id AND tm.person_id = a.person_id),
                'No team') AS team_names
FROM core.absence a
CROSS JOIN LATERAL generate_series(
    a.starts_on::timestamp, LEAST(a.ends_on, a.starts_on + 366)::timestamp, interval '1 day'
) AS d
LEFT JOIN core.person pe ON pe.tenant_id = a.tenant_id AND pe.id = a.person_id
GROUP BY a.tenant_id, d::date, a.person_id
"""

_ABSENCE_DAILY = """
CREATE VIEW curated.v_absence_daily AS
SELECT d.tenant_id, d.day, 'person'::text AS dimension, d.person_id AS dimension_id,
       max(d.person_name) AS dimension_name, count(*) AS absence_days
FROM curated.v_absence_day d
GROUP BY d.tenant_id, d.day, d.person_id
UNION ALL
SELECT d.tenant_id, d.day, 'team', tm.team_id, max(t.name), count(*)
FROM curated.v_absence_day d
LEFT JOIN core.team_member tm ON tm.tenant_id = d.tenant_id AND tm.person_id = d.person_id
LEFT JOIN core.team t ON t.tenant_id = tm.tenant_id AND t.id = tm.team_id
GROUP BY d.tenant_id, d.day, tm.team_id
"""

_SOURCE_PROJECT = """
CREATE VIEW curated.v_source_project AS
SELECT p.tenant_id, p.id AS project_id, p.source, p.name AS project_name,
       CASE WHEN p.status IS NOT NULL THEN CAST(md5(p.status) AS uuid) END AS status_id,
       p.status AS status_name, p.start_date, p.end_date,
       p.client_id, c.name AS client_name
FROM core.project p
LEFT JOIN core.client c ON c.tenant_id = p.tenant_id AND c.id = p.client_id
"""

_COMMENTS = (
    "COMMENT ON VIEW curated.v_absence_day IS 'One row per person and day of absence. Dates"
    " only: no absence type is stored. The chat tools do not read this view.'",
    "COMMENT ON VIEW curated.v_absence_daily IS 'Absence days per day and dimension value"
    " (dimension person or team). The chat tools do not read this view.'",
    "COMMENT ON VIEW curated.v_source_project IS 'One row per project of a source (column"
    " source: notion, jira, asana or moco), with the names of its status and its client."
    " status_id is a key made from the status text.'",
)


def upgrade() -> None:
    op.execute("SET LOCAL ROLE aiad_curated_owner")
    for statement in (_ABSENCE_DAY, _ABSENCE_DAILY, _SOURCE_PROJECT, *_COMMENTS):
        op.execute(statement)
    op.execute("RESET ROLE")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS curated.v_source_project")
    op.execute("DROP VIEW IF EXISTS curated.v_absence_daily")
    op.execute("DROP VIEW IF EXISTS curated.v_absence_day")
