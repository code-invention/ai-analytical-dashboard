"""Rebuild the curated hours aggregates for the job's tenant (REQ-019, REQ-066).

Runs as the `aggregate.refresh` job that the outbox dispatcher enqueues after a sync. A full
rebuild per tenant is idempotent, so a duplicate or reordered job leaves the same rows.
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


# Drafts and ignored invoices are not invoiced. An invoice without a client takes its project's.
_CLEAR_INVOICES = "DELETE FROM curated.agg_invoice_monthly"
_INVOICES = text(
    "INSERT INTO curated.agg_invoice_monthly"
    " (tenant_id, period_month, client_id, project_id, currency, net_amount, invoice_count)"
    " SELECT i.tenant_id, date_trunc('month', i.invoice_date)::date,"
    " COALESCE(i.client_id, p.client_id), i.project_id, i.currency, sum(i.net_amount), count(*)"
    " FROM core.invoice i LEFT JOIN core.project p"
    " ON p.tenant_id = i.tenant_id AND p.id = i.project_id"
    " WHERE COALESCE(i.status, '') NOT IN ('draft', 'ignored')"
    " GROUP BY 1, 2, 3, 4, 5"
)


async def refresh_hours(session: AsyncSession, as_of: date | None = None) -> None:
    """Replace the tenant's rows; `as_of` ends open contracts (default: today, Berlin time)."""
    await session.execute(_LOCK)
    for statement in _CLEAR:
        await session.execute(text(statement))
    await session.execute(_HOURS)
    await session.execute(_CAPACITY, {"as_of": as_of or datetime.now(ZoneInfo(TIMEZONE)).date()})


async def refresh_invoices(session: AsyncSession) -> None:
    """Replace the tenant's monthly invoice rows (same lock as the hours refresh)."""
    await session.execute(_LOCK)
    await session.execute(text(_CLEAR_INVOICES))
    await session.execute(_INVOICES)


async def handle_refresh(session: AsyncSession, job: Job) -> None:
    """Handler for the `aggregate.refresh` job kind."""
    await refresh_hours(session)
    await refresh_invoices(session)
