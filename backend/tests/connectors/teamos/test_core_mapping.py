"""TeamOS raw-to-core mapping on synthetic pages, on the tenant session (RLS)."""

import json
from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timedelta
from typing import Any, cast

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.teamos.connector import SOURCE
from aiad.connectors.teamos.core_mapping import map_deferred_links, map_teamos
from aiad.connectors.teamos.mapping import ALLOWLISTS, client_source_id
from aiad.sync.backfill import run_backfill
from aiad.sync.contract import Connector, ConnectorDescription, RawRecord, SyncPage
from aiad.sync.hooks import HOOKS
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, opened, worker_engine  # noqa: F401

DESCRIPTION = ConnectorDescription(SOURCE, ALLOWLISTS)
CLIENT = "cccccccc000000000000000000000001"
PROJECT = "dddddddd000000000000000000000001"
TABLES = ("core.document", "core.project", "core.client")


def _client(name: str | None = "Synthetic Client") -> RawRecord:
    return RawRecord("client", CLIENT, {"name": name, "status": "Active", "industry": "SYN"})


def _project(client_ids: list[str], name: str | None = "Synthetic Project") -> RawRecord:
    payload = {"name": name, "client_ids": client_ids, "status": "Running", "team_ids": ["u-1"]}
    return RawRecord("project", PROJECT, payload)


def _document(source_id: str, kind: str, title: str | None = "Synthetic Doc") -> RawRecord:
    payload = {
        "title": title,
        "url": f"https://example.invalid/{source_id}",
        "last_edited": "2026-11-30T10:15:00.000Z",
        "kind": kind,
    }
    return RawRecord("document", source_id, payload)


FULL_PAGE = (
    _client(),
    _project([CLIENT]),
    _document(CLIENT, "client"),
    _document(PROJECT, "project"),
)


async def _page(engine: AsyncEngine, records: Sequence[RawRecord]) -> Any:
    async def job(session: AsyncSession) -> Any:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_teamos(session, TENANT, records)

    return await run_job(engine, TENANT, job)


async def _end(engine: AsyncEngine) -> int:
    return await run_job(engine, TENANT, lambda s: map_deferred_links(s, TENANT))


async def _scalars(engine: AsyncEngine, sql: str) -> list[Any]:
    async with tenant_session(engine, TenantContext(TENANT, "test", ("worker",))) as session:
        return list((await session.execute(text(sql))).scalars())


async def _rows(engine: AsyncEngine, sql: str) -> list[tuple[Any, ...]]:
    async with tenant_session(engine, TenantContext(TENANT, "test", ("worker",))) as session:
        return [tuple(row) for row in await session.execute(text(sql))]


async def _count(engine: AsyncEngine, table: str, where: str = "true") -> int:
    sql = f"SELECT count(*) FROM {table} WHERE {where}"  # noqa: S608
    return int((await _scalars(engine, sql))[0])


@pytest.fixture
async def db(worker_engine: AsyncEngine, migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    async def wipe(session: AsyncSession) -> None:
        for table in TABLES:
            await session.execute(text(f"DELETE FROM {table} WHERE source = 'notion'"))  # noqa: S608
        await session.execute(text("DELETE FROM raw.record WHERE source = 'notion'"))

    def wipe_events() -> None:
        # The worker role cannot delete events; the owner does.
        owner = create_engine(migrated_url)
        with owner.begin() as conn:
            conn.execute(text("DELETE FROM app.outbox_event WHERE source = 'notion'"))
        owner.dispose()

    await run_job(worker_engine, TENANT, wipe)
    wipe_events()
    yield worker_engine
    await run_job(worker_engine, TENANT, wipe)
    wipe_events()


@pytest.mark.integration
@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-016")
async def test_req005_a_page_maps_client_project_and_both_documents(db: AsyncEngine) -> None:
    counts = await _page(db, FULL_PAGE)
    assert (counts.upserted, counts.skipped) == (4, 0)
    assert await _scalars(db, "SELECT name FROM core.client") == ["Synthetic Client"]
    linked = await _scalars(
        db,
        "SELECT p.name || '|' || p.status || '|' || c.name FROM core.project p"
        " JOIN core.client c ON c.id = p.client_id",
    )
    assert linked == ["Synthetic Project|Running|Synthetic Client"]
    assert await _count(db, "core.document") == 2
    assert (
        await _count(db, "core.document", f"source_id = '{CLIENT}' AND client_id IS NOT NULL") == 1
    )
    assert (
        await _count(db, "core.document", f"source_id = '{PROJECT}' AND project_id IS NOT NULL")
        == 1
    )
    edited = await _scalars(db, "SELECT DISTINCT last_edited_at::text FROM core.document")
    assert edited == ["2026-11-30 10:15:00+00"]


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_a_project_before_its_client_is_linked_at_run_end(db: AsyncEngine) -> None:
    await _page(db, [_project([CLIENT]), _document(CLIENT, "client")])
    assert await _count(db, "core.project", "client_id IS NOT NULL") == 0
    await _page(db, [_client()])
    assert await _end(db) == 2
    assert await _count(db, "core.project", "client_id IS NOT NULL") == 1
    assert await _count(db, "core.document", "client_id IS NOT NULL") == 1
    assert await _end(db) == 0


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_the_first_existing_client_wins_and_unknown_ones_are_ignored(
    db: AsyncEngine,
) -> None:
    await _page(db, [_client(), _project(["eeeeeeee000000000000000000000009", CLIENT])])
    assert await _count(db, "core.project", "client_id IS NOT NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-005")
async def test_req005_the_same_page_twice_creates_no_duplicates(db: AsyncEngine) -> None:
    await _page(db, FULL_PAGE)
    before = [await _count(db, t) for t in TABLES]
    await _page(db, FULL_PAGE)
    after = [await _count(db, t) for t in TABLES]
    assert before == after == [2, 1, 1]


@pytest.mark.integration
@pytest.mark.req("REQ-005")
async def test_req005_a_record_without_a_name_is_skipped_and_counted(db: AsyncEngine) -> None:
    page = [_client(None), _project([], name="  "), _document("ffff", "page", title=None)]
    counts = await _page(db, page)
    assert (counts.upserted, counts.skipped) == (0, 3)
    assert [await _count(db, t) for t in TABLES] == [0, 0, 0]


@pytest.mark.integration
@pytest.mark.req("REQ-077")
async def test_req077_a_value_the_allowlist_filter_drops_does_not_reach_core(
    db: AsyncEngine,
) -> None:
    # The filter drops a list that holds an object; without it the client lookup would fail.
    raw = RawRecord(
        "project", PROJECT, {"name": "Synthetic Project", "client_ids": [{"id": CLIENT}]}
    )
    counts = await run_job(db, TENANT, lambda s: map_teamos(s, TENANT, [raw]))
    assert counts.upserted == 1
    assert await _count(db, "core.project", "client_id IS NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-005")
async def test_req005_a_malformed_edit_time_is_stored_as_unknown(db: AsyncEngine) -> None:
    doc = RawRecord("document", "ffff", {"title": "Synthetic Doc", "last_edited": "not-a-date"})
    await _page(db, [doc])
    assert await _count(db, "core.document", "last_edited_at IS NULL") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_projects_that_cannot_link_do_not_use_up_the_run_end_limit(
    db: AsyncEngine,
) -> None:
    lost = RawRecord(
        "project", "00000000000000000000000000000001", {"name": "Lost", "client_ids": []}
    )
    await _page(db, [lost, _project([CLIENT])])
    await _page(db, [_client()])
    assert await run_job(db, TENANT, lambda s: map_deferred_links(s, TENANT, limit=1)) == 1
    assert (
        await _count(db, "core.project", f"source_id = '{PROJECT}' AND client_id IS NOT NULL") == 1
    )


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_an_error_after_the_core_rows_are_written_rolls_back_all_of_them(
    db: AsyncEngine,
) -> None:
    async def job(session: AsyncSession) -> None:
        await write_raw(session, TENANT, DESCRIPTION, FULL_PAGE)
        await map_teamos(session, TENANT, FULL_PAGE)
        assert (await session.execute(text("SELECT count(*) FROM core.document"))).scalar() == 2
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError):
        await run_job(db, TENANT, job)
    assert await _count(db, "raw.record", "source = 'notion'") == 0
    assert [await _count(db, t) for t in TABLES] == [0, 0, 0]


class _TwoPages:
    """Page 1 maps; page 2 holds an entity the TeamOS mapper rejects."""

    def __init__(self) -> None:
        self._description = ConnectorDescription(SOURCE, {**ALLOWLISTS, "deal": frozenset({"x"})})

    def describe(self) -> ConnectorDescription:
        return self._description

    async def _pages(self) -> AsyncIterator[SyncPage]:
        yield SyncPage(list(FULL_PAGE), "p2")
        yield SyncPage([_client("Other"), RawRecord("deal", "1", {"x": 1})], None)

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
            conn.execute(text(f"DELETE FROM {table} WHERE source = 'notion'"))  # noqa: S608
        conn.execute(
            text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'notion')"),
            {"t": TENANT},
        )
    try:
        with pytest.raises(ValueError, match="does not map"):
            await run_backfill(db, TENANT, SOURCE, opened(cast(Connector, _TwoPages())))
        with owner.connect() as conn:
            cursor = conn.execute(
                text("SELECT cursor_value FROM app.sync_cursor WHERE source = 'notion'")
            ).scalar()
        assert cursor == "p2"
        assert await _count(db, "core.client", "name = 'Other'") == 0
        assert await _count(db, "core.client", "name = 'Synthetic Client'") == 1
    finally:
        with owner.begin() as conn:
            for table in clean:
                conn.execute(text(f"DELETE FROM {table} WHERE source = 'notion'"))  # noqa: S608
        owner.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-005")
async def test_req005_a_repeated_key_in_one_page_keeps_the_last_record(db: AsyncEngine) -> None:
    page = [_client("First"), _client("Last"), _document("ffff", "page", "Doc")]
    counts = await _page(db, page)
    assert counts.upserted == 2
    assert await _scalars(db, "SELECT name FROM core.client") == ["Last"]


@pytest.mark.integration
@pytest.mark.req("REQ-005")
async def test_req005_an_edit_time_without_a_zone_is_stored_as_utc(db: AsyncEngine) -> None:
    doc = RawRecord("document", "ffff", {"title": "Doc", "last_edited": "2026-11-30T10:15:00"})
    await _page(db, [doc])
    stored = await _scalars(db, "SELECT last_edited_at FROM core.document")
    assert stored[0].utcoffset() == timedelta(0)
    assert stored[0].replace(tzinfo=None) == datetime(2026, 11, 30, 10, 15)


@pytest.mark.integration
@pytest.mark.req("REQ-016")
async def test_req016_another_tenant_sees_no_teamos_rows(db: AsyncEngine) -> None:
    await _page(db, FULL_PAGE)
    async with tenant_session(db, TenantContext(OTHER_TENANT, "test", ("worker",))) as session:
        assert (await session.execute(text("SELECT count(*) FROM core.client"))).scalar() == 0


@pytest.mark.req("REQ-016")
def test_req016_the_notion_source_registers_the_page_and_run_end_steps() -> None:
    hooks = HOOKS[SOURCE]
    assert hooks.after_page is map_teamos
    assert hooks.after_run is map_deferred_links


_EVENTS = "SELECT entity_id, action FROM app.outbox_event WHERE source = 'notion' ORDER BY 1"


@pytest.mark.integration
@pytest.mark.req("REQ-021")
async def test_req021_a_new_document_publishes_one_event_in_the_same_transaction(
    db: AsyncEngine,
) -> None:
    await _page(db, FULL_PAGE)
    events = await _rows(db, _EVENTS)
    assert events == [(CLIENT, "created"), (PROJECT, "created")]


@pytest.mark.integration
@pytest.mark.req("REQ-021")
async def test_req021_the_same_edit_time_in_a_second_sync_publishes_nothing(
    db: AsyncEngine,
) -> None:
    await _page(db, FULL_PAGE)
    await _page(db, FULL_PAGE)
    assert len(await _rows(db, _EVENTS)) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-021")
async def test_req021_a_new_edit_time_publishes_an_updated_event_once(db: AsyncEngine) -> None:
    await _page(db, FULL_PAGE)
    edited = _document(CLIENT, "client")
    payload = {**edited.payload, "last_edited": "2026-12-01T08:00:00.000Z"}
    changed = RawRecord("document", CLIENT, payload)
    await _page(db, [changed])
    await _page(db, [changed])
    assert await _rows(db, _EVENTS) == [
        (CLIENT, "created"),
        (CLIENT, "updated"),
        (PROJECT, "created"),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-021")
async def test_req021_a_page_rolled_back_after_mapping_leaves_no_event(db: AsyncEngine) -> None:
    async def job(session: AsyncSession) -> None:
        await map_teamos(session, TENANT, FULL_PAGE)
        raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError):
        await run_job(db, TENANT, job)
    assert await _rows(db, _EVENTS) == []


@pytest.mark.integration
@pytest.mark.req("REQ-030")
async def test_req030_name_derived_clients_merge_and_keep_the_first_display_name(
    db: AsyncEngine,
) -> None:
    key = client_source_id("a" * 32, "Acme GmbH")
    assert key == client_source_id("a" * 32, " acme  gmbh")
    p1, p2 = "dddddddd000000000000000000000011", "dddddddd000000000000000000000012"

    def project(source_id: str, name: str) -> RawRecord:
        return RawRecord("project", source_id, {"name": name, "client_ids": [key]})

    await _page(db, [RawRecord("client", key, {"name": "Acme GmbH"}), project(p1, "Synthetic A")])
    await _page(db, [RawRecord("client", key, {"name": "acme gmbh"}), project(p2, "Synthetic B")])
    assert await _scalars(db, "SELECT name FROM core.client WHERE source = 'notion'") == [
        "Acme GmbH"
    ]
    assert await _count(db, "core.project p JOIN core.client c ON c.id = p.client_id", "true") == 2
    assert await _scalars(
        db, "SELECT count(DISTINCT client_id) FROM core.project WHERE source = 'notion'"
    ) == [1]


@pytest.mark.integration
@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-030")
async def test_req005_the_start_date_and_valid_links_reach_core_project(db: AsyncEngine) -> None:
    payload = {
        "name": "Synthetic Project",
        "client_ids": [],
        "start_date": "2026-03-01",
        "links": {"prd": "https://example.com/prd", "figma": "javascript:alert(1)", "board": None},
    }
    await _page(db, [RawRecord("project", PROJECT, payload)])
    rows = await _rows(db, "SELECT start_date::text, links::text FROM core.project")
    assert rows == [("2026-03-01", '{"prd": "https://example.com/prd"}')]
    # The three text sections are stored cleaned and cut (AIAD-398).
    sections = {"overview": "A\x07B", "success_criteria": "x" * 3000, "business_value": "  "}
    await _page(db, [RawRecord("project", PROJECT, {"name": "Synthetic Project", **sections})])
    texts = await _rows(
        db, "SELECT overview, length(success_criteria), business_value FROM core.project"
    )
    assert texts == [("AB", 2000, None)]
    # A later page edit that removes the links clears them.
    await _page(db, [RawRecord("project", PROJECT, {"name": "Synthetic Project"})])
    assert await _rows(db, "SELECT start_date::text, links::text FROM core.project") == [
        (None, None)
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-077")
async def test_req005_the_team_reaches_core_project_cleaned_again(db: AsyncEngine) -> None:
    team = {
        "role": ["Lead", "Sponsor", None, "Dev"],
        "name": ["Alex Example", "Pat​ Example", None, "x@example.com"],
        "responsibilities": ["Delivery", "ask pat@example.com", None],
    }
    await _page(db, [RawRecord("project", PROJECT, {"name": "Synthetic Project", "team": team})])
    rows = await _rows(db, "SELECT team::text FROM core.project")
    assert json.loads(rows[0][0]) == [
        {"role": "Lead", "name": "Alex Example", "responsibilities": "Delivery"},
        {"role": "Sponsor", "name": "Pat Example", "responsibilities": None},
        {"role": "Dev", "name": None, "responsibilities": None},
    ]
    # A later sync without a table clears the stored team.
    await _page(db, [RawRecord("project", PROJECT, {"name": "Synthetic Project"})])
    assert await _rows(db, "SELECT team IS NULL FROM core.project") == [(True,)]
