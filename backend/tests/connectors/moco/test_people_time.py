import json
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime
from typing import Any, cast

import httpx
import pytest
import respx
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.moco.areas import ALL_ENTITIES
from aiad.connectors.moco.connector import (
    DESCRIPTION,
    MocoConnector,
    _months_back,
    _parse_cursor,
    _Window,
)
from aiad.connectors.moco.mapping import (
    CoreCounts,
    map_deferred_time_entries,
    map_people_time,
    person_name,
)
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import RawRecord, SyncPage
from aiad.sync.http import SourceClient
from aiad.sync.raw_writer import filter_payload, write_raw
from aiad.tenancy.worker import run_job
from connectors.moco.conftest import BASE, NEVER_STORE, TODAY, NoWait
from sync.conftest import TENANT
from sync.recorder import CallRecorder

WINDOW = "2024-11-26:2026-11-26"


async def _collect(pages: AsyncIterator[SyncPage]) -> list[SyncPage]:
    return [page async for page in pages]


def _records(pages: Sequence[SyncPage]) -> list[RawRecord]:
    return [record for page in pages for record in page.records]


@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-007")
async def test_req003_req007_backfill_reads_every_entity_in_order_and_ends(
    connector: MocoConnector,
) -> None:
    pages = await _collect(connector.backfill(None))
    assert [p.next_cursor for p in pages] == [
        "user:2:2024-11-26:2026-11-26",
        "customer:1:2024-11-26:2026-11-26",
        "project:1:2024-11-26:2026-11-26",
        "employment:1:2024-11-26:2026-11-26",
        "employment:2:2024-11-26:2026-11-26",
        "absence:1:2024-11-26:2026-11-26",
        "time_entry:1:2024-11-26:2026-11-26",
        "time_entry:2:2024-11-26:2026-11-26",
        "invoice:1:2024-11-26:2026-11-26",
        "planned_billing:1:2024-11-26:2026-11-26",
        "cost_rate:1:2024-11-26:2026-11-26",
        None,
    ]
    counts = {e: sum(r.entity == e for r in _records(pages)) for e in DESCRIPTION.entities}
    assert counts == {
        "user": 2,
        "employment": 2,
        "absence": 1,
        "time_entry": 2,
        "customer": 1,
        "project": 1,
        "task": 1,
        "budget": 1,
        "invoice": 1,
        "planned_billing": 1,
        "cost_rate": 2,
    }


@pytest.mark.req("REQ-007")
async def test_req007_backfill_resumes_at_the_checkpointed_page(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    pages = await _collect(connector.backfill(f"time_entry:1:{WINDOW}"))
    entities = {"time_entry", "invoice", "planned_billing", "cost_rate"}
    assert {r.entity for r in _records(pages)} == entities
    assert {c.url.path for c in recorder.calls} == {
        "/api/v1/activities",
        "/api/v1/invoices",
        "/api/v1/projects/payment_schedules",
        "/api/v1/account/internal_hourly_rates",
    }
    for bad in ("nope:1", "time_entry:0", "time_entry:1:garbage", "time_entry:1:2024-01-01:x:y"):
        with pytest.raises(ValueError, match="cursor"):
            await _collect(connector.backfill(bad))


@pytest.mark.req("REQ-007")
async def test_req007_resume_on_a_later_day_keeps_the_cursor_window(
    recorder: CallRecorder, connector: MocoConnector
) -> None:
    later = MocoConnector(
        connector._client, today=lambda: date(2026, 12, 20), page_size=2, areas=ALL_ENTITIES
    )
    await _collect(later.backfill(f"time_entry:1:{WINDOW}"))
    assert recorder.calls[0].url.params["from"] == "2024-11-26"
    assert recorder.calls[0].url.params["to"] == "2026-11-26"
    # An old cursor without a window still resumes, with a fresh window.
    recorder.calls.clear()
    await _collect(later.backfill("time_entry:1"))
    assert recorder.calls[0].url.params["from"] == "2024-12-20"


@pytest.mark.req("REQ-007")
async def test_req007_backfill_window_is_24_months(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    await _collect(connector.backfill("time_entry:1"))
    assert recorder.calls[0].url.params["from"] == "2024-11-26"
    assert recorder.calls[0].url.params["to"] == "2026-11-26"
    assert recorder.calls[0].url.params["per_page"] == "2"


@pytest.mark.req("REQ-008")
async def test_req008_incremental_selects_by_modification_time_not_record_date(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    pages = await _collect(connector.incremental(None, None))
    assert {c.url.path for c in recorder.calls} == {
        "/api/v1/users",
        "/api/v1/users/employments",
        "/api/v1/schedules",
        "/api/v1/activities",
        "/api/v1/companies",
        "/api/v1/projects",
        "/api/v1/invoices",
        "/api/v1/projects/payment_schedules",
        "/api/v1/account/internal_hourly_rates",
    }
    for call in recorder.calls:
        if call.url.path.endswith("internal_hourly_rates"):
            continue  # No change filter: it lists the rates of the last three years.
        assert call.url.params["updated_after"] == "2026-10-22T00:00:00Z"
        assert "from" not in call.url.params
        assert "to" not in call.url.params
    # The window is kept in the cursor, in the incremental shape.
    assert pages[0].next_cursor == "user:2:20261022T000000Z"
    recorder.calls.clear()
    later = MocoConnector(
        connector._client, today=lambda: date(2026, 12, 20), page_size=2, areas=ALL_ENTITIES
    )
    await _collect(later.incremental("time_entry:1:2026-10-22", None))
    assert recorder.calls[0].url.params["updated_after"] == "2026-10-22T00:00:00Z"


@pytest.mark.req("REQ-002")
async def test_req002_every_call_is_a_get(connector: MocoConnector, recorder: CallRecorder) -> None:
    await _collect(connector.backfill(None))
    await connector.reconcile()
    await connector.live_lookup("time_entry_description", "3001")
    assert recorder.calls
    assert {c.method for c in recorder.calls} == {"GET"}


@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
async def test_req003_req077_allowlist_drops_never_store_fields_before_storage(
    connector: MocoConnector,
) -> None:
    stored = [
        filter_payload(DESCRIPTION.entities[r.entity], dict(r.payload))
        for r in _records(await _collect(connector.backfill(None)))
    ]
    dump = json.dumps(stored)
    assert [value for value in NEVER_STORE if value in dump] == []
    assert any(item.get("hours") == 7.5 for item in stored)


@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
async def test_req003_req077_logs_carry_no_record_content(connector: MocoConnector) -> None:
    with structlog.testing.capture_logs() as logs:
        await _collect(connector.backfill(None))
    dump = json.dumps(logs, default=str)
    assert logs
    assert [value for value in NEVER_STORE if value in dump] == []
    assert "ada@example.invalid" not in dump


@pytest.mark.req("REQ-003")
async def test_req003_reconcile_returns_source_ids_per_entity(connector: MocoConnector) -> None:
    assert await connector.reconcile() == {
        "user": {"9001", "9002"},
        "employment": {"7001", "7002"},
        "absence": {"5001"},
        "time_entry": {"3001", "3002"},
        "customer": {"1"},
        "project": {"2001"},
        "task": {"4001"},
        "budget": {"2001"},
        "invoice": {"6001"},
        "planned_billing": {"8001"},
        "cost_rate": {"9001-2025", "9001-2026"},
    }


@pytest.mark.req("REQ-077")
async def test_req077_live_lookup_returns_the_description_and_rejects_other_kinds(
    connector: MocoConnector,
) -> None:
    assert await connector.live_lookup("time_entry_description", "3001") == {
        "description": "SYN-DESCRIPTION-secret"
    }
    with pytest.raises(ValueError, match="unsupported"):
        await connector.live_lookup("time_entry_description", "../users")
    with pytest.raises(ValueError, match="unsupported"):
        await connector.live_lookup("user", "9001")
    with pytest.raises(ValueError, match="unsupported"):
        await connector.live_lookup("time_entry_description", "٣٠٠١")


@pytest.mark.req("REQ-002")
async def test_req002_test_connection_reports_success(connector: MocoConnector) -> None:
    assert await connector.test_connection() is True


@pytest.mark.req("REQ-007")
def test_req007_months_back_clamps_the_day() -> None:
    assert _months_back(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert _months_back(date(2026, 1, 15), 2) == date(2025, 11, 15)


@pytest.mark.req("REQ-003")
def test_req003_person_name_joins_the_parts() -> None:
    assert person_name({"firstname": "Ada", "lastname": "Synthetic"}) == "Ada Synthetic"
    assert person_name({"firstname": "Ada", "lastname": None}) == "Ada"


# Database tests: raw and core after a full synthetic sync.
DUMP = "SELECT row_to_json(t)::text FROM (SELECT * FROM {table}) t"
TABLES = (
    "raw.record",
    "core.person",
    "core.person_identity",
    "core.team",
    "core.team_member",
    "core.employment_contract",
    "core.absence",
    "core.time_entry",
)
WIPE = (
    "core.time_entry",
    "core.absence",
    "core.employment_contract",
    "core.team_member",
    "core.team",
    "core.person_identity",
    "core.person",
    "core.task",
    "core.project",
)


async def _sync(engine: AsyncEngine, connector: MocoConnector) -> CoreCounts:
    # These tests cover people and time; test_projects_finance.py maps the rest.
    records = [
        r
        for r in _records(await _collect(connector.backfill(None)))
        if r.entity in ("user", "employment", "absence", "time_entry")
    ]

    async def job(session: AsyncSession) -> CoreCounts:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_people_time(session, TENANT, records)

    return await run_job(engine, TENANT, job)


async def _defer_time_entries(engine: AsyncEngine, connector: MocoConnector) -> CoreCounts:
    """Store everything, but map only the time entries: their people are not in core yet."""
    records = _records(await _collect(connector.backfill(None)))

    async def job(session: AsyncSession) -> CoreCounts:
        await write_raw(session, TENANT, DESCRIPTION, records)
        entries = [r for r in records if r.entity == "time_entry"]
        return await map_people_time(session, TENANT, entries)

    return await run_job(engine, TENANT, job)


async def _scalars(engine: AsyncEngine, sql: str) -> list[Any]:
    async def job(session: AsyncSession) -> list[Any]:
        return list((await session.execute(text(sql))).scalars())

    return await run_job(engine, TENANT, job)


@pytest.fixture
async def moco_db(worker_engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    async def wipe(session: AsyncSession) -> None:
        for table in WIPE:
            await session.execute(text(f"DELETE FROM {table}"))  # noqa: S608
        await session.execute(text("DELETE FROM raw.record WHERE source = 'moco'"))

    await run_job(worker_engine, TENANT, wipe)
    yield worker_engine
    await run_job(worker_engine, TENANT, wipe)


@pytest.mark.integration
@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
async def test_req003_req077_full_sync_leaves_no_never_store_value_in_raw_or_core(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    with structlog.testing.capture_logs() as logs:
        await _sync(moco_db, connector)
    log_dump = "".join(str(event) for event in logs)
    assert logs
    assert [v for v in (*NEVER_STORE, "ada@example.invalid") if v in log_dump] == []
    for table in TABLES:
        dump = "".join(await _scalars(moco_db, DUMP.format(table=table)))
        assert dump
        assert [v for v in NEVER_STORE if v in dump] == [], table
    assert len(await _scalars(moco_db, "SELECT 1 FROM raw.record WHERE source = 'moco'")) == 7


@pytest.mark.integration
@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
async def test_req003_req077_absence_stores_only_person_and_dates(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    columns = await _scalars(
        moco_db,
        "SELECT column_name FROM information_schema.columns"
        " WHERE table_schema = 'core' AND table_name = 'absence'",
    )
    assert set(columns) == {
        "id",
        "tenant_id",
        "source",
        "source_id",
        "person_id",
        "starts_on",
        "ends_on",
    }
    rows = await _scalars(
        moco_db, "SELECT starts_on::text || '|' || ends_on::text FROM core.absence"
    )
    assert rows == ["2026-11-02|2026-11-02"]


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_people_contracts_and_time_entries_map_into_core(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    counts = await _sync(moco_db, connector)
    assert (counts.upserted, counts.deferred) == (7, 0)
    people = await _scalars(moco_db, "SELECT name || '|' || active FROM core.person ORDER BY name")
    assert people == ["Ada Synthetic|true", "Bo Fixture|false"]
    teams = await _scalars(
        moco_db,
        "SELECT t.name FROM core.team_member m JOIN core.team t ON t.id = m.team_id",
    )
    assert teams == ["Team Alpha"]
    hours = await _scalars(
        moco_db,
        "SELECT weekly_target_hours::text FROM core.employment_contract ORDER BY source_id",
    )
    assert hours == ["40.00", "20.50"]
    entries = await _scalars(
        moco_db,
        "SELECT hours::text || '|' || billable || '|' || (task_id IS NULL)"
        " FROM core.time_entry ORDER BY source_id",
    )
    assert entries == ["7.50|true|false", "2.25|false|true"]


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_a_second_run_creates_no_duplicates(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    await _sync(moco_db, connector)
    for table, expected in (
        ("core.person", 2),
        ("core.employment_contract", 2),
        ("core.absence", 1),
        ("core.time_entry", 2),
    ):
        assert len(await _scalars(moco_db, f"SELECT 1 FROM {table}")) == expected  # noqa: S608


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_time_entries_wait_for_their_person(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    counts = await _defer_time_entries(moco_db, connector)
    assert counts.deferred == 2
    assert await _scalars(moco_db, "SELECT 1 FROM core.time_entry") == []


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_a_deferred_time_entry_is_mapped_once_its_person_exists(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    first = await _defer_time_entries(moco_db, connector)
    assert first.deferred == 2

    async def later_run(session: AsyncSession) -> CoreCounts:
        # A page without time entries leaves the backlog alone and counts no deferrals.
        page = await map_people_time(session, TENANT, await _user_records(connector))
        assert (page.upserted, page.deferred) == (2, 0)
        return await map_deferred_time_entries(session, TENANT)

    counts = await run_job(moco_db, TENANT, later_run)
    assert (counts.upserted, counts.deferred) == (2, 0)
    assert len(await _scalars(moco_db, "SELECT 1 FROM core.time_entry")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_unmappable_deferred_entries_do_not_starve_a_mappable_one(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _defer_time_entries(moco_db, connector)
    # Their source ids sort before the real ones, and their person never exists.
    stuck = [
        RawRecord(
            "time_entry",
            str(i),
            {
                "id": i,
                "date": "2026-11-02",
                "hours": 1.0,
                "billable": True,
                "project": {"id": 2001},
                "task": None,
                "user": {"id": 8888},
            },
        )
        for i in (1, 2)
    ]

    async def add(session: AsyncSession) -> None:
        await write_raw(session, TENANT, DESCRIPTION, stuck)

    await run_job(moco_db, TENANT, add)
    users = await _user_records(connector)

    async def people(session: AsyncSession) -> CoreCounts:
        return await map_people_time(session, TENANT, users)

    await run_job(moco_db, TENANT, people)

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_deferred_time_entries(session, TENANT, limit=1)

    assert (await run_job(moco_db, TENANT, run)).upserted == 1
    assert (await run_job(moco_db, TENANT, run)).upserted == 1
    assert (await run_job(moco_db, TENANT, run)).upserted == 0
    assert len(await _scalars(moco_db, "SELECT 1 FROM core.time_entry")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_entries_without_a_project_do_not_starve_a_mappable_one(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _defer_time_entries(moco_db, connector)
    # Their person exists after the user page maps, but they have no project and sort first.
    stuck = [
        RawRecord(
            "time_entry",
            str(i),
            {
                "id": i,
                "date": "2026-11-02",
                "hours": 1.0,
                "billable": True,
                "project": None,
                "task": None,
                "user": {"id": 9001},
            },
        )
        for i in (1, 2)
    ]
    users = await _user_records(connector)

    async def setup(session: AsyncSession) -> None:
        await write_raw(session, TENANT, DESCRIPTION, stuck)
        await map_people_time(session, TENANT, users)

    await run_job(moco_db, TENANT, setup)

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_deferred_time_entries(session, TENANT, limit=1)

    assert (await run_job(moco_db, TENANT, run)).upserted == 1
    assert (await run_job(moco_db, TENANT, run)).upserted == 1
    assert len(await _scalars(moco_db, "SELECT 1 FROM core.time_entry")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_a_changed_user_email_reaches_the_identity(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    edited = [
        RawRecord(r.entity, r.source_id, {**r.payload, "email": "new@example.invalid"})
        for r in await _user_records(connector)
    ]

    async def change(session: AsyncSession) -> None:
        await map_people_time(session, TENANT, edited)

    await run_job(moco_db, TENANT, change)
    emails = await _scalars(moco_db, "SELECT email FROM core.person_identity")
    assert emails == ["new@example.invalid"] * 2


async def _user_records(connector: MocoConnector) -> list[RawRecord]:
    return [r for r in _records(await _collect(connector.backfill(None))) if r.entity == "user"]


@contextmanager
def _moco_with(
    answer: Callable[[httpx.Request], httpx.Response],
) -> Iterator[tuple[CallRecorder, MocoConnector]]:
    recorder = CallRecorder(answer)
    budget = RequestBudget(limit=1000, window_seconds=120, reserve=0, clock=NoWait())
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        recorder.install(router)
        yield (
            recorder,
            MocoConnector(
                SourceClient("moco", BASE, budget),
                today=lambda: TODAY,
                page_size=10,
                areas=ALL_ENTITIES,
            ),
        )


def _serving(by_path: dict[str, list[dict[str, Any]]]) -> Callable[[httpx.Request], httpx.Response]:
    def answer(request: httpx.Request) -> httpx.Response:
        found = request.url.params.get("page", "1") == "1"
        return httpx.Response(200, json=by_path.get(request.url.path, []) if found else [])

    return answer


@pytest.mark.req("REQ-077")
async def test_req077_records_stay_inside_the_retention_window() -> None:
    user = {"id": 9001}
    served = {
        "/api/v1/schedules": [
            {"id": 1, "date": "2026-11-02", "user": user},
            {"id": 2, "date": "2027-02-01", "user": user},
            {"id": 3, "date": "2020-01-01", "user": user},
        ],
        "/api/v1/activities": [
            {"id": 11, "date": "2026-11-02", "user": user},
            {"id": 12, "date": "2020-01-01", "user": user},
        ],
        "/api/v1/users/employments": [
            {"id": 21, "from": "2020-01-01", "to": None, "user": user},
            {"id": 22, "from": "2018-01-01", "to": "2019-12-31", "user": user},
        ],
    }
    with _moco_with(_serving(served)) as (recorder, moco):
        await _collect(moco.backfill("absence:1"))
        # Backfill asks for the rolling window plus the current year only.
        assert recorder.calls[0].url.params["to"] == "2026-12-31"
        incremental = _records(await _collect(moco.incremental(None, None)))
        backfill = _records(await _collect(moco.backfill(None)))
        reconciled = await moco.reconcile()
    # Employments and incremental runs have no date filter, so the connector drops the rest.
    expected = {("absence", "1"), ("time_entry", "11"), ("employment", "21")}
    assert {(r.entity, r.source_id) for r in incremental} == expected
    assert {(r.entity, r.source_id) for r in backfill} == expected
    assert {(e, i) for e, ids in reconciled.items() for i in ids} == expected


@pytest.mark.req("REQ-003")
async def test_req003_a_failed_source_call_leaks_no_record_content() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "SYN-DESCRIPTION-secret"})

    with _moco_with(refuse) as (_, moco):
        with pytest.raises(httpx.HTTPStatusError) as caught:
            await _collect(moco.backfill(None))
    assert "SYN-DESCRIPTION-secret" not in str(caught.value)
    assert "403" in str(caught.value)


@pytest.mark.req("REQ-003")
async def test_req003_a_response_that_is_not_a_list_is_rejected() -> None:
    def odd(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": 1})

    with _moco_with(odd) as (_, moco):
        with pytest.raises(ValueError, match="unexpected user response shape"):
            await _collect(moco.backfill(None))


@pytest.mark.req("REQ-003")
async def test_req003_an_unknown_entity_is_refused_before_any_write() -> None:
    with pytest.raises(ValueError, match="does not map entity"):
        await map_people_time(cast(AsyncSession, None), TENANT, [RawRecord("deal", "1", {})])


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_contracts_and_absences_of_an_unknown_person_are_deferred(
    moco_db: AsyncEngine,
) -> None:
    records = [
        RawRecord("employment", "1", {"id": 1, "user": {"id": 777}, "from": "2026-01-01"}),
        RawRecord("absence", "2", {"id": 2, "user": {"id": 777}, "date": "2026-11-02"}),
    ]

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_people_time(session, TENANT, records)

    counts = await run_job(moco_db, TENANT, run)
    assert (counts.upserted, counts.deferred) == (0, 2)


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_a_moved_entry_follows_its_new_id_and_name_project(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    moved = next(
        r for r in _records(await _collect(connector.backfill(None))) if r.source_id == "3001"
    )
    payload = {**moved.payload, "project": {"id": 2002, "name": "Moved To"}, "task": None}

    async def move(session: AsyncSession) -> CoreCounts:
        record = RawRecord("time_entry", "3001", payload)
        await write_raw(session, TENANT, DESCRIPTION, [record])
        return await map_people_time(session, TENANT, [record])

    counts = await run_job(moco_db, TENANT, move)
    assert (counts.upserted, counts.deferred) == (1, 0)
    projects = await _scalars(
        moco_db,
        "SELECT p.source_id || '|' || p.name FROM core.time_entry e"
        " JOIN core.project p ON p.id = e.project_id WHERE e.source_id = '3001'",
    )
    assert projects == ["2002|Moved To"]


@pytest.mark.integration
@pytest.mark.req("REQ-003")
@pytest.mark.req("REQ-077")
async def test_req003_req077_role_name_reaches_person_and_raw_holds_only_the_name(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    roles = await _scalars(moco_db, "SELECT coalesce(role, '-') FROM core.person ORDER BY name")
    assert roles == ["Synthetic Engineer", "-"]
    raw = await _scalars(
        moco_db,
        "SELECT payload->'role'::text FROM raw.record"
        " WHERE source = 'moco' AND entity = 'user' AND source_id = '9001'",
    )
    assert raw == [{"name": "Synthetic Engineer"}]


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_a_user_without_a_role_object_keeps_a_null_role(
    moco_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(moco_db, connector)
    stripped = [
        RawRecord(r.entity, r.source_id, {k: v for k, v in r.payload.items() if k != "role"})
        for r in await _user_records(connector)
    ]

    async def change(session: AsyncSession) -> None:
        await map_people_time(session, TENANT, stripped)

    await run_job(moco_db, TENANT, change)
    assert await _scalars(moco_db, "SELECT role FROM core.person") == [None, None]


SINCE = datetime(2026, 11, 30, 10, 15, tzinfo=UTC)


@pytest.mark.req("REQ-008")
async def test_req008_incremental_sends_the_exact_since_on_every_request_and_after_a_resume(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    pages = await _collect(connector.incremental(None, SINCE))
    assert pages[0].next_cursor == "user:2:20261130T101500Z"
    filtered = [c for c in recorder.calls if not c.url.path.endswith("internal_hourly_rates")]
    assert {c.url.params["updated_after"] for c in filtered} == {"2026-11-30T10:15:00Z"}
    recorder.calls.clear()
    # A resume keeps the window of the cursor, not a later since.
    later = SINCE.replace(hour=12)
    await _collect(connector.incremental("time_entry:2:20261130T101500Z", later))
    assert recorder.calls[0].url.params["updated_after"] == "2026-11-30T10:15:00Z"


@pytest.mark.req("REQ-008")
async def test_req008_naive_since_is_rejected(connector: MocoConnector) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        connector.incremental(None, datetime(2026, 11, 30, 10, 15))


@pytest.mark.req("REQ-008")
def test_req008_cursor_round_trip_for_incremental_and_backfill_windows() -> None:
    assert _parse_cursor("time_entry:2:20261130T101500Z") == ("time_entry", 2, _Window(SINCE))
    assert _Window(SINCE).encode() == "20261130T101500Z"
    old = datetime(2026, 11, 30, tzinfo=UTC)
    assert _parse_cursor("time_entry:2:2026-11-30") == ("time_entry", 2, _Window(old))
    backfill = _Window(date(2024, 11, 1), date(2026, 11, 30))
    assert _parse_cursor("time_entry:2:2024-11-01:2026-11-30") == ("time_entry", 2, backfill)
    assert backfill.encode() == "2024-11-01:2026-11-30"
    for bad in ("time_entry:2:2026-11-30T10:15:00Z", "time_entry:2:2024-11-01:2026-11-30:x"):
        with pytest.raises(ValueError, match="invalid cursor"):
            _parse_cursor(bad)
