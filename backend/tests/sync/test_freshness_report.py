from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad import cli
from aiad.sync.freshness_report import (
    SourceFreshness,
    format_report,
    fresh_hours,
    freshness_report,
    week_start,
)
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.req("REQ-075")

WEEK = "2026-W49"
START = datetime(2026, 11, 30, tzinfo=UTC)
TENANT = "fresh-report"


def _hourly(skip: set[int]) -> list[datetime]:
    return [START + timedelta(hours=h, minutes=5) for h in range(-1, 168) if h not in skip]


def test_req075_week_start_is_monday_utc() -> None:
    assert week_start(WEEK) == START


@pytest.mark.parametrize("bad", ["2026-49", "2026-W54", "W49", "2026-W00", ""])
def test_req075_week_start_rejects_bad_weeks(bad: str) -> None:
    with pytest.raises(ValueError):
        week_start(bad)


def test_req075_six_stale_hours_of_168_give_96_4_percent() -> None:
    # A run at hh:05 is fresh for the hour starts hh+1:00 (55 min old); skipping 6 runs
    # leaves 6 hour starts that have no run under 60 minutes old.
    ends = _hourly(skip={10, 20, 30, 40, 50, 60})
    assert fresh_hours(START, ends) == 162
    row = SourceFreshness("tenant-1", "moco", 162, round(100 * 162 / 168, 1), None)
    assert row.percent == 96.4
    assert row.meets_target


def test_req075_no_runs_means_no_fresh_hours_and_below_target() -> None:
    assert fresh_hours(START, []) == 0
    assert not SourceFreshness("tenant-1", "moco", 0, 0.0, None).meets_target


def test_req075_run_exactly_60_minutes_old_is_stale() -> None:
    assert fresh_hours(START, [START - timedelta(minutes=60)]) == 0
    assert fresh_hours(START, [START - timedelta(minutes=59)]) == 1


def test_req075_report_text_has_no_tenant_name() -> None:
    row = SourceFreshness("tenant-1", "moco", 162, 96.4, 3.5)
    text_out = format_report(WEEK, [row])
    assert "moco: 96.4% fresh (162/168), deletions age 3.5h, ok" in text_out


@pytest.fixture
async def engine(owner_url: str, migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    sync = create_engine(migrated_url)
    with sync.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                " VALUES (:t, 'Fresh Tenant', 'live', true)"
            ),
            {"t": TENANT},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, enabled) VALUES (:t, 'moco', true)"
            ),
            {"t": TENANT},
        )
        for ended in _hourly(skip={10, 20, 30, 40, 50, 60}):
            conn.execute(
                text(
                    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, started_at,"
                    " ended_at) VALUES (:t, 'moco', 'incremental', 'success', :e, :e)"
                ),
                {"t": TENANT, "e": ended},
            )
        conn.execute(
            text(
                "INSERT INTO app.sync_run (tenant_id, source, job_type, status, started_at,"
                " ended_at) VALUES (:t, 'moco', 'reconcile', 'success', :e, :e)"
            ),
            {"t": TENANT, "e": START + timedelta(days=7) - timedelta(hours=5)},
        )
    eng = create_async_engine(owner_url)
    yield eng
    await eng.dispose()
    with sync.begin() as conn:
        for table in ("app.sync_run", "app.connector", "app.tenant"):
            conn.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t"), {"t": TENANT})  # noqa: S608
    sync.dispose()


async def test_req075_report_reads_sync_run_and_reconcile_age(engine: AsyncEngine) -> None:
    mine = [r for r in await freshness_report(engine, WEEK) if r.source == "moco"]
    row = next(r for r in mine if r.fresh_hours == 162)
    assert (row.percent, row.deletion_age_hours) == (96.4, 5.0)
    assert row.tenant.startswith("tenant-")


@pytest.mark.parametrize(("percent", "code"), [(96.4, 0), (95.0, 0), (94.9, 1)])
async def test_req075_cli_exit_code_follows_the_95_percent_target(
    percent: float,
    code: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class _Engine:
        async def dispose(self) -> None:
            return None

    async def fake(_engine: object, _week: str) -> list[SourceFreshness]:
        return [SourceFreshness("tenant-1", "moco", 0, percent, None)]

    class _Settings:
        def owner_database_url(self) -> str:
            return "postgresql+psycopg://unused"

    monkeypatch.setattr(cli, "get_settings", _Settings)
    monkeypatch.setattr(cli, "create_async_engine", lambda _url: _Engine())
    monkeypatch.setattr(cli, "freshness_report", fake)
    assert await cli._freshness_report(WEEK) == code
    assert f"{percent:.1f}% fresh" in capsys.readouterr().out
