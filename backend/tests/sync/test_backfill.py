from collections.abc import AsyncIterator, Mapping
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.sync import hooks
from aiad.sync.access_check import AccessCheck
from aiad.sync.backfill import (
    BACKFILL,
    make_backfill_handler,
    parse_quiet_hours,
    preferred_start,
    queue_backfill,
    run_backfill,
)
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage
from aiad.sync.queue import Job
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from sync.conftest import TENANT, opened, role_url
from sync.fake import ALLOWLIST

PAGES = 5
WINDOW = parse_quiet_hours("08:00-18:00")
RECORDS = "SELECT entity, source_id FROM raw.record WHERE source = :s ORDER BY 1, 2"
RUNS = "SELECT * FROM app.sync_run WHERE source = :s ORDER BY started_at"
CURSOR = "SELECT cursor_value FROM app.sync_cursor WHERE source = :s"
CLEANUP = ("raw.record", "app.sync_run", "app.sync_cursor", "app.connector")


class Killed(Exception):  # noqa: N818 - stands for a crash, not an error to handle
    pass


class PagedConnector:
    """PAGES pages of one issue and one worklog each; cursor "p<n>" starts at page n."""

    def __init__(self, source: str, kill_after: int | None = None) -> None:
        self._description = ConnectorDescription(source, {"issue": ALLOWLIST, "worklog": ALLOWLIST})
        self.kill_after = kill_after
        self.cursors: list[str | None] = []

    def describe(self) -> ConnectorDescription:
        return self._description

    async def check_access(self) -> AccessCheck:
        return AccessCheck(True, None, None, ())

    async def _pages(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        self.cursors.append(cursor)
        first = int(cursor[1:]) if cursor else 1
        for n in range(first, PAGES + 1):
            if self.kill_after is not None and n > self.kill_after:
                raise Killed
            records = [
                RawRecord("issue", f"I-{n}", {"key": f"I-{n}", "status": "Open"}),
                RawRecord("worklog", f"W-{n}", {"key": f"W-{n}", "status": "Done"}),
            ]
            yield SyncPage(records, f"p{n + 1}" if n < PAGES else None)

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._pages(cursor)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        return self._pages(cursor)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        return {}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {}


def _rows(migrated_url: str, sql: str, source: str) -> list[Any]:
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        rows = list(conn.execute(text(sql), {"s": source}).mappings())
    engine.dispose()
    return rows


def _exec(migrated_url: str, sql: str, **params: Any) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _connector_row(migrated_url: str, source: str) -> None:
    _exec(
        migrated_url,
        "INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s)",
        t=TENANT,
        s=source,
    )


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_backfill_killed_after_page_3_resumes_at_page_4_without_duplicates(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector_row(migrated_url, source)
    with pytest.raises(Killed):
        await run_backfill(
            worker_engine, TENANT, source, opened(PagedConnector(source, kill_after=3))
        )
    assert [r["cursor_value"] for r in _rows(migrated_url, CURSOR, source)] == ["p4"]

    resumed = PagedConnector(source)
    await run_backfill(worker_engine, TENANT, source, opened(resumed))
    assert resumed.cursors == ["p4"]

    clean = f"{source}-clean"
    _connector_row(migrated_url, clean)
    await run_backfill(worker_engine, TENANT, clean, opened(PagedConnector(clean)))
    got = [(r["entity"], r["source_id"]) for r in _rows(migrated_url, RECORDS, source)]
    want = [(r["entity"], r["source_id"]) for r in _rows(migrated_url, RECORDS, clean)]
    assert len(got) == 2 * PAGES
    assert got == want
    for table in CLEANUP:
        _exec(migrated_url, f"DELETE FROM {table} WHERE source = :s", s=clean)  # noqa: S608


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_finished_backfill_is_complete_with_counts_per_entity(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector_row(migrated_url, source)
    await run_backfill(worker_engine, TENANT, source, opened(PagedConnector(source)))
    (run,) = _rows(migrated_url, RUNS, source)
    assert (run["job_type"], run["status"], run["error"]) == ("backfill", "success", None)
    expected = {"read": PAGES, "written": PAGES, "unchanged": 0}
    assert run["counts"] == {"issue": expected, "worklog": expected}
    assert run["records_read"] == 2 * PAGES
    assert _rows(migrated_url, CURSOR, source) == []  # a later backfill starts from the top


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_failed_attempt_is_recorded_and_a_crashed_run_row_is_closed(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector_row(migrated_url, source)
    # The row a killed worker left open.
    _exec(
        migrated_url,
        "INSERT INTO app.sync_run (tenant_id, source, job_type) VALUES (:t, :s, 'backfill')",
        t=TENANT,
        s=source,
    )
    with pytest.raises(Killed):
        await run_backfill(
            worker_engine, TENANT, source, opened(PagedConnector(source, kill_after=1))
        )
    await run_backfill(worker_engine, TENANT, source, opened(PagedConnector(source)))
    runs = _rows(migrated_url, RUNS, source)
    assert [(r["status"], r["error"]) for r in runs] == [
        ("failed", "Interrupted"),
        ("failed", "Killed"),
        ("success", None),
    ]


class _Opener:
    opened: list[tuple[str, str]] = []

    def __init__(self, tenant: str, name: str) -> None:
        self.opened.append((tenant, name))
        self.connector = PagedConnector(name)

    async def __aenter__(self) -> PagedConnector:
        return self.connector

    async def __aexit__(self, *exc: object) -> None:
        return None


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_handler_runs_the_backfill_of_the_job_source(
    worker_engine: AsyncEngine, migrated_url: str, source: str
) -> None:
    _connector_row(migrated_url, source)
    _Opener.opened = []
    handler = make_backfill_handler(worker_engine, _Opener)
    job = Job(None, TENANT, "low", BACKFILL, {"source": source}, 1, 5, "w")  # type: ignore[arg-type]

    async def run(session: AsyncSession) -> None:
        await handler(session, job)

    await run_job(worker_engine, TENANT, run)
    assert _Opener.opened == [(TENANT, source)]
    assert len(_rows(migrated_url, RECORDS, source)) == 2 * PAGES


@pytest.mark.integration
@pytest.mark.req("REQ-012")
async def test_req012_backfill_is_queued_once_on_the_low_lane_and_waits_for_the_evening(
    migrated_url: str, source: str
) -> None:
    noon = datetime(2026, 7, 1, 10, 0, tzinfo=UTC)  # 12:00 in Berlin (summer time)
    admin = TenantContext(TENANT, "u", ("admin",))
    engine = create_async_engine(role_url(migrated_url, "aiad_app"))
    try:

        async def queue() -> bool:
            async with tenant_session(engine, admin) as session:
                return await queue_backfill(session, TENANT, source, noon, WINDOW)

        assert await queue() is True
        assert await queue() is False  # an open job has the key
    finally:
        await engine.dispose()
    key = f"backfill:{source}"
    sql = "SELECT lane, kind, run_after, payload FROM app.job WHERE dedupe_key = :s"
    (job,) = _rows(migrated_url, sql, key)
    assert (job["lane"], job["kind"], job["payload"]) == ("low", BACKFILL, {"source": source})
    assert job["run_after"] == datetime(2026, 7, 1, 16, 0, tzinfo=UTC)  # 18:00 in Berlin
    _exec(migrated_url, "DELETE FROM app.job WHERE dedupe_key = :k", k=key)


@pytest.mark.req("REQ-012")
@pytest.mark.parametrize(
    ("utc", "expected"),
    [
        (datetime(2026, 7, 1, 5, 59, tzinfo=UTC), None),  # 07:59 Berlin
        (datetime(2026, 7, 1, 6, 0, tzinfo=UTC), datetime(2026, 7, 1, 16, 0, tzinfo=UTC)),
        (datetime(2026, 12, 1, 16, 59, tzinfo=UTC), datetime(2026, 12, 1, 17, 0, tzinfo=UTC)),
        (datetime(2026, 7, 1, 16, 0, tzinfo=UTC), None),  # 18:00 ends the window
    ],
)
def test_req012_backfill_avoids_business_hours_in_berlin_time(
    utc: datetime, expected: datetime | None
) -> None:
    assert preferred_start(utc, WINDOW) == expected


@pytest.mark.req("REQ-012")
@pytest.mark.parametrize("value", ["18:00-08:00", "08:00-08:00", "x-y", "08:00"])
def test_req012_invalid_quiet_hours_are_rejected(value: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011
        parse_quiet_hours(value)


class _NoPage(PagedConnector):
    """A connector that ends its iteration without any page."""

    async def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        self.cursors.append(cursor)
        return
        yield


def _stale_cursor(url: str, source: str) -> None:
    _exec(
        url,
        "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
        " VALUES (:t, :s, 'backfill', CAST(:v AS jsonb))",
        t=TENANT,
        s=source,
        v='"p3"',
    )


def _count_finish(monkeypatch: pytest.MonkeyPatch, error: Exception | None = None) -> list[str]:
    calls: list[str] = []

    async def fake(session: AsyncSession, tenant_id: str, source: str) -> None:
        calls.append(source)
        if error:
            raise error

    monkeypatch.setattr(hooks, "finish_run", fake)
    return calls


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_run_without_a_final_page_clears_the_cursor_and_finishes_once(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector_row(migrated_url, source)
    _stale_cursor(migrated_url, source)
    calls = _count_finish(monkeypatch)
    connector = _NoPage(source)
    await run_backfill(worker_engine, TENANT, source, opened(connector))
    assert connector.cursors == ["p3"]
    assert _rows(migrated_url, CURSOR, source) == []
    assert calls == [source]
    assert [r["status"] for r in _rows(migrated_url, RUNS, source)] == ["success"]


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_run_with_a_final_page_finishes_exactly_once(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector_row(migrated_url, source)
    calls = _count_finish(monkeypatch)
    await run_backfill(worker_engine, TENANT, source, opened(PagedConnector(source)))
    assert calls == [source]


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_failing_finish_keeps_the_cursor_and_fails_the_run(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connector_row(migrated_url, source)
    _stale_cursor(migrated_url, source)
    _count_finish(monkeypatch, Killed("finish"))
    with pytest.raises(Killed):
        await run_backfill(worker_engine, TENANT, source, opened(_NoPage(source)))
    assert [r["cursor_value"] for r in _rows(migrated_url, CURSOR, source)] == ["p3"]
    assert [r["status"] for r in _rows(migrated_url, RUNS, source)] == ["failed"]
