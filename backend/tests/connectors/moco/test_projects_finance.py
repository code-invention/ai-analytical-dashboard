import json
from collections.abc import AsyncIterator
from typing import Any, cast

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.moco.connector import DESCRIPTION, MocoConnector
from aiad.connectors.moco.mapping import CoreCounts, map_moco
from aiad.sync.contract import RawRecord, SyncPage
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job
from connectors.moco.conftest import NEVER_STORE
from sync.conftest import OTHER_TENANT, TENANT
from sync.recorder import CallRecorder

SET_CONTEXT = "SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"
FINANCE_TABLES = (
    "core.client",
    "core.project",
    "core.task",
    "core.budget",
    "core.invoice",
    "core.planned_billing",
    "core.internal_cost_rate",
)
WIPE = (
    "core.time_entry",
    *reversed(FINANCE_TABLES),
    "core.absence",
    "core.employment_contract",
    "core.team_member",
    "core.team",
    "core.person_identity",
    "core.person",
)


async def _records(pages: AsyncIterator[SyncPage]) -> list[RawRecord]:
    return [record async for page in pages for record in page.records]


async def _sync(engine: AsyncEngine, connector: MocoConnector) -> CoreCounts:
    records = await _records(connector.backfill(None))

    async def job(session: AsyncSession) -> CoreCounts:
        await write_raw(session, TENANT, DESCRIPTION, records)
        return await map_moco(session, TENANT, records)

    return await run_job(engine, TENANT, job)


async def _scalars(engine: AsyncEngine, sql: str) -> list[Any]:
    async with tenant_session(engine, TenantContext(TENANT, "test", ("worker",))) as session:
        return list((await session.execute(text(sql))).scalars())


@pytest.fixture
async def finance_db(worker_engine: AsyncEngine) -> AsyncIterator[AsyncEngine]:
    async def wipe(session: AsyncSession) -> None:
        for table in WIPE:
            await session.execute(text(f"DELETE FROM {table}"))  # noqa: S608
        await session.execute(text("DELETE FROM raw.record WHERE source = 'moco'"))

    await run_job(worker_engine, TENANT, wipe)
    yield worker_engine
    await run_job(worker_engine, TENANT, wipe)


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_every_finance_entity_lands_in_core_with_the_tenant_id(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    counts = await _sync(finance_db, connector)
    assert counts.deferred == 0
    for table in FINANCE_TABLES:
        sql = f"SELECT tenant_id FROM {table}"  # noqa: S608
        assert await _scalars(finance_db, sql) == [TENANT], table
    assert await _scalars(finance_db, "SELECT name || '|' || active FROM core.client") == [
        "Synthetic GmbH|true"
    ]
    project = await _scalars(
        finance_db,
        "SELECT p.name || '|' || p.status || '|' || p.start_date || '|' || c.name"
        " FROM core.project p JOIN core.client c ON c.id = p.client_id",
    )
    assert project == ["Synthetic Project|active|2026-01-01|Synthetic GmbH"]
    assert await _scalars(finance_db, "SELECT name FROM core.task") == ["Build"]
    assert await _scalars(finance_db, "SELECT budget_amount::text FROM core.budget") == ["50000.50"]
    invoice = await _scalars(
        finance_db,
        "SELECT net_amount::text || '|' || status || '|' || (project_id IS NOT NULL)"
        " FROM core.invoice",
    )
    assert invoice == ["12000.50|sent|true"]
    planned = await _scalars(
        finance_db, "SELECT period_month::text || '|' || amount::text FROM core.planned_billing"
    )
    assert planned == ["2026-12-01|2500.00"]
    rate = await _scalars(
        finance_db,
        "SELECT hourly_cost::text || '|' || valid_from::text FROM core.internal_cost_rate",
    )
    assert rate == ["55.50|2025-01-01"]


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_time_entries_map_in_one_pass_with_their_project_and_task(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    counts = await _sync(finance_db, connector)
    assert counts.deferred == 0
    assert len(await _scalars(finance_db, "SELECT 1 FROM core.time_entry")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-053")
async def test_req053_an_admin_only_context_reads_no_cost_rates(
    finance_db: AsyncEngine, connector: MocoConnector, migrated_url: str
) -> None:
    await _sync(finance_db, connector)
    engine = create_engine(migrated_url)
    try:
        for roles, expected in (("admin", 0), ("employee", 0), ("management", 1)):
            # Curated reads run as aiad_curated_owner with the caller's roles in the session.
            with engine.connect() as conn:
                conn.execute(text(SET_CONTEXT), {"t": TENANT, "r": roles})
                conn.execute(text("SET LOCAL ROLE aiad_curated_owner"))
                rows = conn.execute(text("SELECT 1 FROM core.internal_cost_rate")).all()
                assert len(rows) == expected, roles
    finally:
        engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-053")
async def test_req053_cost_rates_stay_out_of_raw_employment_records(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    raw = await _scalars(
        finance_db, "SELECT payload::text FROM raw.record WHERE entity = 'employment'"
    )
    assert raw
    assert "hourly_cost" not in "".join(raw)
    columns = await _scalars(
        finance_db,
        "SELECT column_name FROM information_schema.columns"
        " WHERE table_schema = 'core' AND table_name = 'employment_contract'",
    )
    assert "hourly_cost" not in columns


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_no_contact_detail_reaches_raw_or_core(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    for table in ("raw.record", *FINANCE_TABLES):
        sql = f"SELECT row_to_json(t)::text FROM (SELECT * FROM {table}) t"  # noqa: S608
        dump = "".join(await _scalars(finance_db, sql))
        assert dump
        assert [v for v in NEVER_STORE if v in dump] == [], table


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_a_second_run_creates_no_duplicates(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    await _sync(finance_db, connector)
    for table in FINANCE_TABLES:
        assert len(await _scalars(finance_db, f"SELECT 1 FROM {table}")) == 1, table  # noqa: S608


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_rows_that_point_to_an_unknown_record_are_deferred(
    finance_db: AsyncEngine,
) -> None:
    records = [
        RawRecord("project", "1", {"id": 1, "name": "P", "customer": {"id": 404}}),
        RawRecord("task", "2", {"id": 2, "name": "T", "project": {"id": 404}}),
        RawRecord("budget", "3", {"id": 3, "amount": 1, "project": {"id": 404}}),
        RawRecord(
            "invoice",
            "4",
            {"id": 4, "date": "2026-01-01", "net_total": 1, "project": {"id": 404}},
        ),
        RawRecord("planned_billing", "5", {"id": 5, "date": "2026-02-03", "net_total": 1}),
        RawRecord("cost_rate", "6", {"id": 6, "user": {"id": 404}, "from": "2026-01-01"}),
    ]

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_moco(session, TENANT, records)

    counts = await run_job(finance_db, TENANT, run)
    assert (counts.upserted, counts.deferred) == (0, 6)


@pytest.mark.integration
@pytest.mark.req("REQ-066")
async def test_req066_another_tenant_sees_none_of_the_finance_rows(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    other = TenantContext(OTHER_TENANT, "test", ("management",))
    for table in FINANCE_TABLES:
        async with tenant_session(finance_db, other) as session:
            rows = await session.execute(text(f"SELECT 1 FROM {table}"))  # noqa: S608
            assert rows.all() == [], table


@pytest.mark.req("REQ-003")
async def test_req003_an_unknown_entity_is_refused_by_the_dispatcher() -> None:
    with pytest.raises(ValueError, match="does not map entity"):
        await map_moco(cast(AsyncSession, None), TENANT, [RawRecord("deal", "1", {})])


@pytest.mark.req("REQ-003")
async def test_req003_backfill_asks_for_invoices_by_date_and_reads_all_planned_billing(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    await _records(connector.backfill("invoice:1"))
    invoice = next(c for c in recorder.calls if c.url.path == "/api/v1/invoices")
    assert invoice.url.params["date_from"] == "2024-11-26"
    assert invoice.url.params["date_to"] == "2026-11-26"
    plan = next(c for c in recorder.calls if c.url.path == "/api/v1/projects/payment_schedules")
    assert "date_from" not in plan.url.params and "from" not in plan.url.params


@pytest.mark.req("REQ-003")
async def test_req003_derived_records_follow_the_project_and_the_contract(
    connector: MocoConnector,
) -> None:
    records = await _records(connector.backfill(None))
    by_entity = {r.entity: r for r in records if r.entity in ("task", "budget", "cost_rate")}
    assert json.loads(json.dumps(by_entity["task"].payload))["project"] == {"id": 2001}
    assert by_entity["budget"].payload["amount"] == 50000.5
    assert by_entity["cost_rate"].source_id == "7001"
    # An employment without a cost derives no cost rate.
    plain = [r for r in records if r.entity == "employment" and r.source_id == "7002"]
    assert plain and not any(r.source_id == "7002" for r in records if r.entity == "cost_rate")
