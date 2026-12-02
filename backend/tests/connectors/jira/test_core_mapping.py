"""Jira raw-to-core mapping on synthetic pages, on the tenant session (RLS)."""

from collections.abc import AsyncIterator, Sequence
from typing import Any, cast

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.jira import core_mapping
from aiad.connectors.jira.connector import SOURCE
from aiad.connectors.jira.core_mapping import _when, map_deferred_jira_links, map_jira
from aiad.connectors.jira.mapping import ALLOWLISTS
from aiad.sync.backfill import run_backfill
from aiad.sync.contract import Connector, ConnectorDescription, RawRecord, SyncPage
from aiad.sync.hooks import HOOKS
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, opened, worker_engine  # noqa: F401

DESCRIPTION = ConnectorDescription(SOURCE, ALLOWLISTS)
TABLES = (
    "core.issue_status_change",
    "core.issue",
    "core.sprint",
    "core.project",
)
CREATED = "2026-11-30T10:15:00.000+0100"
ACCOUNT = "synthetic-account-1"


def _sprint(source_id: str = "10", name: str | None = "Sprint 1") -> RawRecord:
    payload = {"name": name, "state": "active", "start": CREATED, "end": "2026-12-14T10:15:00.000Z"}
    return RawRecord("sprint", source_id, payload)


def _issue(
    source_id: str, key: str, project: str, sprint: str | None = "10", **extra: Any
) -> RawRecord:
    payload = {
        "key": key,
        "project": project,
        "type": "Story",
        "status": "In Progress",
        "priority": "High",
        "assignee_id": ACCOUNT,
        "created": CREATED,
        "resolved": None,
        "sprint_id": sprint,
        **extra,
    }
    return RawRecord("issue", source_id, payload)


def _change(source_id: str, key: str, to: str | None = "Done") -> RawRecord:
    payload = {"issue_key": key, "from": "In Progress", "to": to, "changed_at": CREATED}
    return RawRecord("issue_status_change", source_id, payload)


ISSUE_PAGE = (
    _issue("1", "SYN-1", "SYN"),
    _issue("2", "SYN-2", "SYN"),
    _issue("3", "OTH-1", "OTH"),
    _change("1-100", "SYN-1"),
    _change("1-101", "SYN-1", "Review"),
)


async def _page(engine: AsyncEngine, records: Sequence[RawRecord]) -> Any:
    async def job(session: AsyncSession) -> Any:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_jira(session, TENANT, records)

    return await run_job(engine, TENANT, job)


async def _end(engine: AsyncEngine, **kwargs: Any) -> int:
    return await run_job(engine, TENANT, lambda s: map_deferred_jira_links(s, TENANT, **kwargs))


async def _scalars(engine: AsyncEngine, sql: str) -> list[Any]:
    async with tenant_session(engine, TenantContext(TENANT, "test", ("worker",))) as session:
        return list((await session.execute(text(sql))).scalars())


async def _count(engine: AsyncEngine, table: str, where: str = "true") -> int:
    sql = f"SELECT count(*) FROM {table} WHERE {where}"  # noqa: S608
    return int((await _scalars(engine, sql))[0])


def _seed_person(migrated_url: str) -> None:  # noqa: F811
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        person = conn.execute(
            text(
                "INSERT INTO core.person (tenant_id, name) VALUES (:t, 'Synthetic Person')"
                " RETURNING id"
            ),
            {"t": TENANT},
        ).scalar()
        conn.execute(
            text(
                "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id)"
                " VALUES (:t, :p, 'jira', :a)"
            ),
            {"t": TENANT, "p": person, "a": ACCOUNT},
        )
    owner.dispose()


def _wipe_people(migrated_url: str) -> None:  # noqa: F811
    owner = create_engine(migrated_url)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM core.person_identity WHERE source = 'jira'"))
        conn.execute(text("DELETE FROM core.person WHERE name = 'Synthetic Person'"))
    owner.dispose()


@pytest.fixture
async def db(worker_engine: AsyncEngine, migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    async def wipe(session: AsyncSession) -> None:
        for table in TABLES:
            await session.execute(text(f"DELETE FROM {table} WHERE source = 'jira'"))  # noqa: S608
        await session.execute(text("DELETE FROM raw.record WHERE source = 'jira'"))

    await run_job(worker_engine, TENANT, wipe)
    _wipe_people(migrated_url)
    yield worker_engine
    await run_job(worker_engine, TENANT, wipe)
    _wipe_people(migrated_url)


@pytest.mark.integration
@pytest.mark.req("REQ-016")
@pytest.mark.req("REQ-004")
async def test_req016_sprint_and_issue_pages_map_all_four_tables_with_links(
    db: AsyncEngine,
) -> None:
    await _page(db, [_sprint()])
    counts = await _page(db, ISSUE_PAGE)
    assert (counts.upserted, counts.skipped) == (5, 0)
    assert await _end(db) == 1
    assert await _scalars(db, "SELECT source_id FROM core.project ORDER BY 1") == ["OTH", "SYN"]
    assert await _scalars(db, "SELECT DISTINCT name FROM core.project ORDER BY 1") == [
        "OTH",
        "SYN",
    ]
    assert await _count(db, "core.issue", "project_id IS NOT NULL AND sprint_id IS NOT NULL") == 3
    assert await _count(db, "core.issue_status_change") == 2
    # SYN has two issues in the sprint and OTH one.
    linked = await _scalars(
        db, "SELECT p.source_id FROM core.sprint s JOIN core.project p ON p.id = s.project_id"
    )
    assert linked == ["SYN"]
    stored = await _scalars(db, "SELECT start_date::text FROM core.sprint")
    assert stored == ["2026-11-30"]
    issue = await _scalars(db, "SELECT issue_type || '|' || status FROM core.issue LIMIT 1")
    assert issue == ["Story|In Progress"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_tie_between_projects_goes_to_the_lowest_project_key(
    db: AsyncEngine,
) -> None:
    await _page(db, [_sprint(), _issue("1", "ZZZ-1", "ZZZ"), _issue("2", "AAA-1", "AAA")])
    assert await _end(db) == 1
    linked = await _scalars(
        db, "SELECT p.source_id FROM core.sprint s JOIN core.project p ON p.id = s.project_id"
    )
    assert linked == ["AAA"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_an_issue_before_its_sprint_is_linked_at_run_end(db: AsyncEngine) -> None:
    await _page(db, ISSUE_PAGE)
    assert await _count(db, "core.issue", "sprint_id IS NOT NULL") == 0
    assert await _end(db) == 0
    await _page(db, [_sprint()])
    assert await _end(db) == 4
    assert await _count(db, "core.issue", "sprint_id IS NOT NULL") == 3
    assert await _count(db, "core.sprint", "project_id IS NOT NULL") == 1
    assert await _end(db) == 0


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_issues_that_cannot_link_do_not_use_up_the_run_end_limit(
    db: AsyncEngine,
) -> None:
    lost = _issue("0", "SYN-0", "SYN", sprint="999")
    await _page(db, [lost, _issue("5", "SYN-5", "SYN")])
    await _page(db, [_sprint()])
    assert await _end(db, limit=1) == 2
    assert await _count(db, "core.issue", "source_id = '5' AND sprint_id IS NOT NULL") == 1
    assert await _count(db, "core.issue", "source_id = '0' AND sprint_id IS NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-004")
async def test_req004_the_tal_project_never_reaches_core_but_talx_does(db: AsyncEngine) -> None:
    page = [
        _issue("1", "TAL-1", "TAL"),
        _issue("2", "TALX-1", "TALX"),
        _issue("3", "TAL-2", None),  # type: ignore[arg-type]
        _change("1-100", "TAL-1"),
        _change("2-100", "TALX-1"),
    ]
    counts = await _page(db, page)
    assert (counts.upserted, counts.skipped) == (2, 3)
    assert await _scalars(db, "SELECT issue_key FROM core.issue") == ["TALX-1"]
    assert await _count(db, "core.issue_status_change") == 1
    assert await _scalars(db, "SELECT source_id FROM core.project") == ["TALX"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_the_assignee_is_the_person_of_the_jira_identity_else_null(
    db: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    await _page(db, [_issue("1", "SYN-1", "SYN")])
    assert await _count(db, "core.issue", "assignee_id IS NULL") == 1
    _seed_person(migrated_url)
    await _page(db, [_issue("1", "SYN-1", "SYN")])
    assert await _count(db, "core.issue", "assignee_id IS NOT NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_the_same_page_twice_creates_no_duplicates(db: AsyncEngine) -> None:
    await _page(db, [_sprint(), *ISSUE_PAGE])
    before = [await _count(db, t) for t in TABLES]
    await _page(db, [_sprint(), *ISSUE_PAGE])
    assert before == [await _count(db, t) for t in TABLES] == [2, 3, 1, 2]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_repeated_key_in_one_page_keeps_the_last_record(db: AsyncEngine) -> None:
    page = [_sprint(name="First"), _sprint(name="Last"), _issue("1", "SYN-1", "SYN", status="A")]
    page.append(_issue("1", "SYN-1", "SYN", status="B"))
    counts = await _page(db, page)
    assert counts.upserted == 2
    assert await _scalars(db, "SELECT name FROM core.sprint") == ["Last"]
    assert await _scalars(db, "SELECT status FROM core.issue") == ["B"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_record_that_cannot_fill_a_required_column_is_skipped(
    db: AsyncEngine,
) -> None:
    page = [
        _sprint("11", name=None),
        _issue("1", "SYN-1", "SYN", status=None),
        _issue("2", "SYN-2", "SYN", created="not-a-date"),
        _issue("3", "SYN-3", "SYN", created="2026-11-30T10:15:00"),
        _issue("4", "SYN-4", "SYN"),
        _change("4-1", "SYN-4", to=None),
        _change("9-1", "SYN-404"),
    ]
    counts = await _page(db, page)
    assert (counts.upserted, counts.skipped) == (1, 6)
    assert await _scalars(db, "SELECT issue_key FROM core.issue") == ["SYN-4"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_malformed_resolved_time_is_stored_as_unknown(db: AsyncEngine) -> None:
    await _page(db, [_issue("1", "SYN-1", "SYN", resolved="garbage")])
    assert await _count(db, "core.issue", "resolved_at IS NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_field_the_second_filter_drops_does_not_reach_core(
    db: AsyncEngine,
    migrated_url: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_person(migrated_url)
    narrowed = {**ALLOWLISTS, "issue": ALLOWLISTS["issue"] - {"assignee_id"}}
    monkeypatch.setattr(core_mapping, "ALLOWLISTS", narrowed)
    records = [_issue("1", "SYN-1", "SYN")]
    await run_job(db, TENANT, lambda s: map_jira(s, TENANT, records))
    assert await _count(db, "core.issue", "assignee_id IS NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_an_unknown_entity_raises(db: AsyncEngine) -> None:
    records = [RawRecord("comment", "1", {"body": "x"})]
    with pytest.raises(ValueError, match="does not map"):
        await run_job(db, TENANT, lambda s: map_jira(s, TENANT, records))


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_an_error_after_the_core_rows_are_written_rolls_back_all_of_them(
    db: AsyncEngine,
) -> None:
    async def job(session: AsyncSession) -> None:
        await write_raw(session, TENANT, DESCRIPTION, ISSUE_PAGE)
        await map_jira(session, TENANT, ISSUE_PAGE)
        assert (await session.execute(text("SELECT count(*) FROM core.issue"))).scalar() == 3
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError):
        await run_job(db, TENANT, job)
    assert await _count(db, "raw.record", "source = 'jira'") == 0
    assert [await _count(db, t) for t in TABLES] == [0, 0, 0, 0]


class _TwoPages:
    """Page 1 maps; page 2 holds an entity the Jira mapper rejects."""

    def __init__(self) -> None:
        self._description = ConnectorDescription(SOURCE, {**ALLOWLISTS, "deal": frozenset({"x"})})

    def describe(self) -> ConnectorDescription:
        return self._description

    async def _pages(self) -> AsyncIterator[SyncPage]:
        yield SyncPage([_sprint(), *ISSUE_PAGE], "p2")
        yield SyncPage([_issue("7", "SYN-7", "SYN"), RawRecord("deal", "1", {"x": 1})], None)

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._pages()


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_mapping_error_on_page_2_keeps_the_cursor_and_page_1(
    db: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    owner = create_engine(migrated_url)
    clean = ("app.sync_run", "app.sync_cursor", "app.connector")
    with owner.begin() as conn:
        for table in clean:
            conn.execute(text(f"DELETE FROM {table} WHERE source = 'jira'"))  # noqa: S608
        conn.execute(
            text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'jira')"),
            {"t": TENANT},
        )
    try:
        with pytest.raises(ValueError, match="does not map"):
            await run_backfill(db, TENANT, SOURCE, opened(cast(Connector, _TwoPages())))
        with owner.connect() as conn:
            cursor = conn.execute(
                text("SELECT cursor_value FROM app.sync_cursor WHERE source = 'jira'")
            ).scalar()
        assert cursor == "p2"
        assert await _count(db, "core.issue", "issue_key = 'SYN-7'") == 0
        assert await _count(db, "raw.record", "source = 'jira' AND source_id = '7'") == 0
        assert await _count(db, "core.issue", "issue_key = 'SYN-1'") == 1
    finally:
        with owner.begin() as conn:
            for table in clean:
                conn.execute(text(f"DELETE FROM {table} WHERE source = 'jira'"))  # noqa: S608
        owner.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_another_tenant_sees_no_jira_rows(db: AsyncEngine) -> None:
    await _page(db, ISSUE_PAGE)
    async with tenant_session(db, TenantContext(OTHER_TENANT, "test", ("worker",))) as session:
        assert (await session.execute(text("SELECT count(*) FROM core.issue"))).scalar() == 0


@pytest.mark.req("REQ-016")
def test_req016_the_jira_source_registers_the_page_and_run_end_steps() -> None:
    hooks = HOOKS[SOURCE]
    assert hooks.after_page is map_jira
    assert hooks.after_run is map_deferred_jira_links


@pytest.mark.req("REQ-016")
@pytest.mark.parametrize(
    "value", [CREATED, "2026-11-30T10:15:00.000+01:00", "2026-11-30T09:15:00Z"]
)
def test_req016_a_jira_time_with_a_zone_parses_to_the_same_instant(value: str) -> None:
    parsed = _when({"t": value}, "t")
    assert parsed is not None
    assert parsed == _when({"t": "2026-11-30T09:15:00Z"}, "t")


@pytest.mark.req("REQ-016")
@pytest.mark.parametrize("value", ["not-a-date", "2026-11-30T10:15:00", "", None, 5])
def test_req016_a_malformed_or_zone_less_time_is_unknown(value: object) -> None:
    assert _when({"t": value}, "t") is None
