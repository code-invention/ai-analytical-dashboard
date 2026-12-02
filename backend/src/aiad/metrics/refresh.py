"""Rebuild the curated hours aggregates for the job's tenant (REQ-019, REQ-066).

Runs as the `aggregate.refresh` job that `finish_run` (`aiad.sync.hooks`) queues at the end of a
MOCO run. A full rebuild per tenant is idempotent, so a duplicate or reordered job leaves the
same rows.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.sync.queue import Job
from aiad.sync.scheduler import TIMEZONE

# One refresh per tenant at a time: the outbox enqueues a job per event, and under READ COMMITTED
# a second rebuild would not see the first one's inserts and would hit the primary key.
_LOCK = text(
    "SELECT pg_advisory_xact_lock(hashtext('aiad.aggregate.refresh:'"
    " || current_setting('app.tenant_id')))"
)
# RLS limits every statement to the session's tenant.
_CLEAR = ("DELETE FROM curated.agg_hours_daily", "DELETE FROM curated.agg_capacity_daily")
_HOURS = text(
    "INSERT INTO curated.agg_hours_daily"
    " (tenant_id, day, person_id, project_id, booked_hours, billable_hours)"
    " SELECT tenant_id, entry_date, person_id, project_id, sum(hours),"
    " COALESCE(sum(hours) FILTER (WHERE billable), 0)"
    " FROM core.time_entry GROUP BY tenant_id, entry_date, person_id, project_id"
)
# A working day (Monday to Friday) carries a fifth of the weekly target, and none while absent.
_CAPACITY = text(
    "INSERT INTO curated.agg_capacity_daily (tenant_id, day, person_id, available_hours)"
    " SELECT c.tenant_id, d::date, c.person_id, max(round(c.weekly_target_hours / 5, 2))"
    " FROM core.employment_contract c"
    " CROSS JOIN LATERAL generate_series(c.valid_from::timestamp,"
    " LEAST(COALESCE(c.valid_to, :as_of), :as_of)::timestamp, interval '1 day') AS d"
    " WHERE extract(isodow FROM d) < 6 AND NOT EXISTS ("
    " SELECT 1 FROM core.absence a WHERE a.tenant_id = c.tenant_id"
    " AND a.person_id = c.person_id AND d::date BETWEEN a.starts_on AND a.ends_on)"
    " GROUP BY c.tenant_id, d::date, c.person_id"
)


async def refresh_hours(session: AsyncSession, as_of: date | None = None) -> None:
    """Replace the tenant's rows; `as_of` ends open contracts (default: today, Berlin time)."""
    await session.execute(_LOCK)
    for statement in _CLEAR:
        await session.execute(text(statement))
    await session.execute(_HOURS)
    await session.execute(_CAPACITY, {"as_of": as_of or datetime.now(ZoneInfo(TIMEZONE)).date()})


# State at the end of each day since a project's first issue, one row per project and day.
# The LEFT JOIN keeps days with no open issue, so the latest row is always current.
_ISSUES = text(
    "INSERT INTO curated.agg_issue_daily (tenant_id, day, project_id, open_issues,"
    " overdue_issues, open_bugs, open_bug_age_days_sum, oldest_open_bug_age_days)"
    " SELECT s.tenant_id, d::date, s.project_id, count(i.id),"
    " count(i.id) FILTER (WHERE sp.end_date < d::date),"
    " count(i.id) FILTER (WHERE lower(i.issue_type) = 'bug'),"
    " COALESCE(sum(d::date - i.created_at::date) FILTER (WHERE lower(i.issue_type) = 'bug'), 0),"
    " max(d::date - i.created_at::date) FILTER (WHERE lower(i.issue_type) = 'bug')"
    " FROM (SELECT tenant_id, project_id, min(created_at::date) AS first_day FROM core.issue"
    " WHERE project_id IS NOT NULL GROUP BY tenant_id, project_id) s"
    " CROSS JOIN LATERAL generate_series(s.first_day::timestamp, CAST(:as_of AS timestamp),"
    " interval '1 day') AS d"
    " LEFT JOIN core.issue i ON i.tenant_id = s.tenant_id AND i.project_id = s.project_id"
    " AND i.created_at::date <= d::date"
    " AND (i.resolved_at IS NULL OR i.resolved_at::date > d::date)"
    " LEFT JOIN core.sprint sp ON sp.tenant_id = i.tenant_id AND sp.id = i.sprint_id"
    " GROUP BY s.tenant_id, d::date, s.project_id"
)


async def refresh_issues(session: AsyncSession, as_of: date | None = None) -> None:
    """Replace the tenant's issue snapshots up to `as_of` (default: today, Berlin time)."""
    await session.execute(_LOCK)
    await session.execute(text("DELETE FROM curated.agg_issue_daily"))
    await session.execute(_ISSUES, {"as_of": as_of or datetime.now(ZoneInfo(TIMEZONE)).date()})


async def handle_refresh(session: AsyncSession, job: Job) -> None:
    """Handler for the `aggregate.refresh` job kind."""
    await refresh_hours(session)
    await refresh_issues(session)
