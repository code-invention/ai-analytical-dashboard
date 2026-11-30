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
from connectors.moco.test_people_time import _moco_with, _serving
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
        assert set(await _scalars(finance_db, sql)) == {TENANT}, table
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
    rates = await _scalars(
        finance_db,
        "SELECT hourly_cost::text || '|' || valid_from::text || '|' || valid_to::text"
        " FROM core.internal_cost_rate ORDER BY valid_from",
    )
    assert rates == ["55.50|2025-01-01|2025-12-31", "60.00|2026-01-01|2026-12-31"]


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
        for roles, expected in (("admin", 0), ("employee", 0), ("management", 2)):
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
async def test_req053_no_cost_rate_value_reaches_raw_record(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    raw = "".join(
        await _scalars(finance_db, "SELECT payload::text FROM raw.record WHERE source = 'moco'")
    )
    assert "9001-2025" in raw  # The marker is stored, the value is not.
    assert [v for v in ('"rate"', "hourly_cost", "55.5") if v in raw] == []
    assert len(await _scalars(finance_db, "SELECT 1 FROM core.internal_cost_rate")) == 2


@pytest.mark.integration
@pytest.mark.req("REQ-053")
async def test_req053_a_full_read_replaces_the_rates_of_a_person(
    finance_db: AsyncEngine, connector: MocoConnector
) -> None:
    await _sync(finance_db, connector)
    # The source now lists one rate, for 2025 only: the 2026 row must go.
    page = [RawRecord("cost_rate", "9001-2025", {"user": {"id": 9001}, "year": 2025, "rate": 70})]

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_moco(session, TENANT, page)

    await run_job(finance_db, TENANT, run)
    rates = await _scalars(
        finance_db,
        "SELECT hourly_cost::text || '|' || valid_from::text FROM core.internal_cost_rate",
    )
    assert rates == ["70.00|2025-01-01"]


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
        expected = 2 if table == "core.internal_cost_rate" else 1
        assert len(await _scalars(finance_db, f"SELECT 1 FROM {table}")) == expected, table  # noqa: S608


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
            {"id": 4, "date": "2026-01-01", "net_total": 1, "project_id": 404},
        ),
        RawRecord("planned_billing", "5", {"id": 5, "date": "2026-02-03", "net_total": 1}),
        RawRecord("cost_rate", "6", {"id": 6, "user": {"id": 404}, "year": 2026, "rate": 1}),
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
    assert plan.url.params["from"] == "2024-11-26"
    assert "to" not in plan.url.params


@pytest.mark.req("REQ-003")
async def test_req003_derived_records_follow_the_project_and_the_rates(
    connector: MocoConnector,
) -> None:
    records = await _records(connector.backfill(None))
    by_entity = {r.entity: r for r in records if r.entity in ("task", "budget")}
    assert json.loads(json.dumps(by_entity["task"].payload))["project"] == {"id": 2001}
    assert by_entity["budget"].payload["amount"] == 50000.5
    rates = {r.source_id: r.payload["rate"] for r in records if r.entity == "cost_rate"}
    assert rates == {"9001-2025": 55.5, "9001-2026": 60.0}


@pytest.mark.req("REQ-003")
async def test_req003_archived_clients_projects_and_rates_are_requested(
    connector: MocoConnector, recorder: CallRecorder
) -> None:
    await _records(connector.backfill(None))
    calls = {c.url.path: c.url.params for c in recorder.calls}
    assert calls["/api/v1/companies"]["include_archived"] == "true"
    assert calls["/api/v1/companies"]["type"] == "customer"
    assert calls["/api/v1/projects"]["include_archived"] == "true"
    assert calls["/api/v1/account/internal_hourly_rates"]["years"] == "2024,2025,2026"
    assert "page" not in calls["/api/v1/account/internal_hourly_rates"]
    assert calls["/api/v1/projects/payment_schedules"]["from"] == "2024-11-26"


@pytest.mark.integration
@pytest.mark.req("REQ-003")
async def test_req003_a_time_entry_on_an_archived_project_maps(
    finance_db: AsyncEngine,
) -> None:
    served = {
        "/api/v1/users": [{"id": 9001, "firstname": "Ada", "active": True}],
        "/api/v1/companies": [{"id": 1, "name": "Synthetic GmbH", "active": False}],
        "/api/v1/projects": [
            {"id": 2002, "name": "Old", "active": False, "customer": {"id": 1}},
        ],
        "/api/v1/activities": [
            {
                "id": 3101,
                "date": "2026-11-02",
                "hours": 1.0,
                "billable": True,
                "project": {"id": 2002},
                "task": None,
                "user": {"id": 9001},
            }
        ],
    }
    with _moco_with(_serving(served)) as (_, moco):
        records = await _records(moco.backfill(None))

    async def run(session: AsyncSession) -> CoreCounts:
        return await map_moco(session, TENANT, records)

    counts = await run_job(finance_db, TENANT, run)
    assert counts.deferred == 0
    found = await _scalars(
        finance_db,
        "SELECT p.status FROM core.time_entry e JOIN core.project p ON p.id = e.project_id"
        " WHERE e.source_id = '3101'",
    )
    assert found == ["inactive"]
