from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.moco.areas import (
    ALL_ENTITIES,
    AREAS,
    DEFAULT_ENTITIES,
    load_areas,
    parse_areas,
)
from aiad.connectors.moco.connector import DESCRIPTION, MocoConnector
from aiad.connectors.moco.mapping import map_moco
from aiad.sync.contract import RawRecord, SyncPage
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.worker import run_job
from connectors.moco.conftest import respond
from connectors.moco.test_people_time import _moco_with
from connectors.moco.test_projects_finance import _scalars, finance_db  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, worker_engine  # noqa: F401
from sync.recorder import CallRecorder

DEFAULT_PATHS = {"/api/v1/users", "/api/v1/schedules", "/api/v1/activities"}
OFF_ENTITIES = {"employment", "customer", "project", "task", "budget", "invoice", "planned_billing"}


async def _records(pages: AsyncIterator[SyncPage]) -> list[RawRecord]:
    return [record async for page in pages for record in page.records]


def _paths(recorder: CallRecorder) -> set[str]:
    return {call.url.path for call in recorder.calls}


@pytest.mark.req("REQ-086")
def test_req086_no_config_turns_on_users_absences_and_time_entries_only() -> None:
    assert parse_areas(None) == DEFAULT_ENTITIES == {"user", "absence", "time_entry"}
    assert parse_areas({}) == DEFAULT_ENTITIES
    assert parse_areas({"areas": {}}) == DEFAULT_ENTITIES


@pytest.mark.req("REQ-086")
def test_req086_a_given_area_overrides_its_default_and_a_missing_one_keeps_it() -> None:
    config = {"areas": {"projects": True, "users": False}}
    assert parse_areas(config) == {"absence", "time_entry", "project", "task", "budget"}
    assert parse_areas({"areas": dict.fromkeys(AREAS, True)}) == ALL_ENTITIES


@pytest.mark.req("REQ-086")
@pytest.mark.parametrize(
    "config",
    [
        {"areas": {"contacts": True}},
        {"areas": {"projects": "yes"}},
        {"areas": {"projects": 1}},
        {"areas": ["projects"]},
        ["areas"],
    ],
)
def test_req086_a_bad_config_fails_closed(config: Any) -> None:
    with pytest.raises(ValueError, match="moco"):
        parse_areas(config)


@pytest.mark.req("REQ-086")
async def test_req086_default_runs_send_requests_only_to_the_three_default_paths() -> None:
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        assert (await default.check_access()).ok
        await _records(default.backfill(None))
        await _records(default.incremental(None, None))
        reconciled = await default.reconcile()
    assert _paths(recorder) == DEFAULT_PATHS
    assert set(reconciled) == DEFAULT_ENTITIES


@pytest.mark.req("REQ-086")
async def test_req086_projects_and_invoices_read_again_when_they_are_on() -> None:
    with _moco_with(respond) as (recorder, moco):
        areas = parse_areas({"areas": {"projects": True, "invoices": True}})
        on = MocoConnector(moco._client, today=moco._today, page_size=2, areas=areas)
        records = await _records(on.backfill(None))
    assert _paths(recorder) == DEFAULT_PATHS | {"/api/v1/projects", "/api/v1/invoices"}
    assert {r.entity for r in records} == DEFAULT_ENTITIES | {
        "project",
        "task",
        "budget",
        "invoice",
    }


@pytest.mark.req("REQ-086")
async def test_req086_a_cursor_on_an_off_entity_continues_with_the_next_one_that_is_on() -> None:
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        pages = [p async for p in default.backfill("customer:1")]
    assert _paths(recorder) == {"/api/v1/schedules", "/api/v1/activities"}
    assert pages[-1].next_cursor is None


@pytest.mark.req("REQ-086")
async def test_req086_a_cursor_after_the_last_entity_that_is_on_ends_the_run() -> None:
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        assert [p async for p in default.backfill("invoice:1")] == []
    assert recorder.calls == []


@pytest.mark.req("REQ-086")
async def test_req086_reconcile_reports_no_key_for_an_off_entity() -> None:
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        reconciled = await default.reconcile()
    assert OFF_ENTITIES.isdisjoint(reconciled)
    assert "/api/v1/invoices" not in _paths(recorder)


def _seed_config(url: str, tenant: str, config: str | None) -> None:
    engine = create_engine(url)  # The superuser seeds; the worker role only reads.
    try:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM app.connector WHERE source = 'moco'"))
            if config is not None:
                conn.execute(
                    text(
                        "INSERT INTO app.connector (tenant_id, source, config)"
                        " VALUES (:t, 'moco', CAST(:c AS jsonb))"
                    ),
                    {"t": tenant, "c": config},
                )
    finally:
        engine.dispose()


async def _load(engine: AsyncEngine, tenant: str) -> frozenset[str]:
    async def job(session: AsyncSession) -> frozenset[str]:
        return await load_areas(session, tenant)

    return await run_job(engine, tenant, job)


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_each_tenant_loads_its_own_config(
    worker_engine: AsyncEngine,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_config(migrated_url, TENANT, '{"areas": {"invoices": true}}')
    assert await _load(worker_engine, TENANT) == DEFAULT_ENTITIES | {"invoice"}
    assert await _load(worker_engine, OTHER_TENANT) == DEFAULT_ENTITIES
    _seed_config(migrated_url, TENANT, None)
    assert await _load(worker_engine, TENANT) == DEFAULT_ENTITIES


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_a_stored_bad_config_fails_the_load(
    worker_engine: AsyncEngine,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    _seed_config(migrated_url, TENANT, '{"areas": {"projects": "yes"}}')
    try:
        with pytest.raises(ValueError, match="true or false"):
            await _load(worker_engine, TENANT)
    finally:
        _seed_config(migrated_url, TENANT, None)


async def _sync(engine: AsyncEngine, connector: MocoConnector) -> None:
    records = await _records(connector.backfill(None))

    async def job(session: AsyncSession) -> None:
        await write_raw(session, TENANT, DESCRIPTION, records)
        await map_moco(session, TENANT, records)

    await run_job(engine, TENANT, job)


@pytest.mark.integration
@pytest.mark.req("REQ-086")
@pytest.mark.req("REQ-003")
async def test_req086_a_default_sync_stores_no_off_area_record_and_only_id_and_name_stubs(
    finance_db: AsyncEngine,  # noqa: F811
) -> None:
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        await _sync(finance_db, default)
    assert _paths(recorder) == DEFAULT_PATHS
    entities = await _scalars(finance_db, "SELECT DISTINCT entity FROM raw.record")
    assert set(entities) == DEFAULT_ENTITIES
    for table in ("client", "budget", "invoice", "planned_billing", "internal_cost_rate"):
        assert await _scalars(finance_db, f"SELECT 1 FROM core.{table}") == [], table  # noqa: S608
    assert await _scalars(finance_db, "SELECT 1 FROM core.employment_contract") == []
    stubs = await _scalars(
        finance_db,
        "SELECT source_id || '|' || name || '|' || coalesce(client_id::text, '-')"
        " || coalesce(status, '-') || coalesce(start_date::text, '-') FROM core.project",
    )
    assert stubs == ["2001|Synthetic Project|---"]
    assert await _scalars(finance_db, "SELECT source_id || '|' || name FROM core.task") == [
        "4001|Build"
    ]
    entry = await _scalars(
        finance_db,
        "SELECT payload::text FROM raw.record WHERE entity = 'time_entry' AND source_id = '3001'",
    )
    assert "Synthetic GmbH" not in entry[0]
    assert "customer" not in entry[0]
    assert len(await _scalars(finance_db, "SELECT 1 FROM core.time_entry")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-086")
async def test_req086_switching_an_area_off_leaves_stored_records_unchanged(
    finance_db: AsyncEngine,  # noqa: F811
    connector: MocoConnector,  # noqa: F811
) -> None:
    await _sync(finance_db, connector)
    before = await _scalars(finance_db, "SELECT count(*) FROM raw.record")
    invoices = await _scalars(finance_db, "SELECT 1 FROM core.invoice")
    assert invoices
    with _moco_with(respond) as (recorder, moco):
        default = MocoConnector(moco._client, today=moco._today, page_size=2)
        await _sync(finance_db, default)
        await default.reconcile()
    assert "/api/v1/invoices" not in _paths(recorder)
    assert await _scalars(finance_db, "SELECT count(*) FROM raw.record") == before
    assert await _scalars(finance_db, "SELECT 1 FROM core.invoice") == invoices
    names = await _scalars(finance_db, "SELECT name FROM core.project")
    assert names == ["Synthetic Project"]
