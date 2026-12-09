"""Weekly freshness report from app.sync_run (REQ-075, REQ-009).

For each enabled polled connector, an hour of the ISO week counts as fresh when a successful
backfill or incremental run ended less than 60 minutes before the start of that hour. The target
is 95% of the 168 hours. The age of deletions is the age of the newest successful reconcile run
at the end of the week (REQ-009 runs nightly, so 24 hours or less is on target).

The output holds source names, percentages and hours only. Tenants appear as `tenant-1`,
`tenant-2` in sorted order, never by name (REQ-077). The command only reads and runs as
aiad_owner, so every query groups by tenant_id explicitly.
"""

import re
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

TARGET_PERCENT = 95.0
MAX_AGE = timedelta(minutes=60)
HOURS_IN_WEEK = 168
_WEEK = re.compile(r"^(\d{4})-W(\d{2})$")
_SYNC_JOBS = ("backfill", "incremental")


@dataclass(frozen=True)
class SourceFreshness:
    tenant: str
    source: str
    fresh_hours: int
    percent: float
    deletion_age_hours: float | None

    @property
    def meets_target(self) -> bool:
        return self.percent >= TARGET_PERCENT


def week_start(iso_week: str) -> datetime:
    """Monday 00:00 UTC of an ISO week such as `2026-W49`; ValueError when it is not valid."""
    match = _WEEK.match(iso_week)
    if match is None:
        raise ValueError("week must look like 2026-W49")
    try:
        monday = date.fromisocalendar(int(match[1]), int(match[2]), 1)
    except ValueError as error:
        raise ValueError("week is not an ISO week") from error
    return datetime(monday.year, monday.month, monday.day, tzinfo=UTC)


def fresh_hours(start: datetime, sync_ends: list[datetime]) -> int:
    """Hours of the week with a successful sync that ended less than 60 minutes earlier."""
    ends = sorted(sync_ends)
    count = 0
    for hour in range(HOURS_IN_WEEK):
        at = start + timedelta(hours=hour)
        i = bisect_right(ends, at)
        if i and at - ends[i - 1] < MAX_AGE:
            count += 1
    return count


async def freshness_report(engine: AsyncEngine, iso_week: str) -> list[SourceFreshness]:
    start = week_start(iso_week)
    end = start + timedelta(hours=HOURS_IN_WEEK)
    window = {"from": start - MAX_AGE, "to": end}
    async with engine.connect() as conn:
        connectors = (
            await conn.execute(
                text(
                    "SELECT tenant_id, source FROM app.connector WHERE enabled"
                    " ORDER BY tenant_id, source"
                )
            )
        ).all()
        runs = (
            await conn.execute(
                text(
                    "SELECT tenant_id, source, job_type, ended_at FROM app.sync_run"
                    " WHERE status = 'success' AND ended_at < :to AND ("
                    "   (job_type = ANY(:jobs) AND ended_at >= :from) OR job_type = 'reconcile')"
                ),
                {**window, "jobs": list(_SYNC_JOBS)},
            )
        ).all()
    syncs: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    deletions: dict[tuple[str, str], datetime] = {}
    for tenant_id, source, job_type, ended_at in runs:
        key = (tenant_id, source)
        if job_type == "reconcile":
            deletions[key] = max(ended_at, deletions.get(key, ended_at))
        else:
            syncs[key].append(ended_at)
    labels = {t: f"tenant-{i}" for i, t in enumerate(sorted({c[0] for c in connectors}), 1)}
    report = []
    for tenant_id, source in connectors:
        fresh = fresh_hours(start, syncs[(tenant_id, source)])
        reconciled = deletions.get((tenant_id, source))
        age = None if reconciled is None else (end - reconciled).total_seconds() / 3600
        percent = round(100 * fresh / HOURS_IN_WEEK, 1)
        report.append(SourceFreshness(labels[tenant_id], source, fresh, percent, age))
    return report


def format_report(iso_week: str, report: list[SourceFreshness]) -> str:
    lines = [f"Freshness report {iso_week} (target {TARGET_PERCENT:.0f}% of {HOURS_IN_WEEK} hours)"]
    for row in report:
        age = "none" if row.deletion_age_hours is None else f"{row.deletion_age_hours:.1f}h"
        verdict = "ok" if row.meets_target else "BELOW TARGET"
        lines.append(
            f"{row.tenant} {row.source}: {row.percent:.1f}% fresh"
            f" ({row.fresh_hours}/{HOURS_IN_WEEK}), deletions age {age}, {verdict}"
        )
    if not report:
        lines.append("no enabled connectors")
    return "\n".join(lines) + "\n"
