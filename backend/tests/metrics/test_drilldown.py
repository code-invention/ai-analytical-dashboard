"""Drill-down API on a migrated database: records sum to the KPI, tenant and role limits (REQ-028).

Synthetic data: client C with projects P1 and P2, persons A and B in one team, six time entries
(January 20 h booked and 16 h billable, February 10 h and 10 h), open issues and four deals.
"""

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.metrics import drilldown
from aiad.metrics.refresh import refresh_hours, refresh_issues
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from metrics.test_query_api import http_client

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
C, P1, P2, A, B, TEAM, S1, CO, OC, OP, OPE = (
    f"00000000-0000-0000-0000-{n:012d}" for n in range(1, 12)
)
AS_OF = date(2026, 2, 20)

_SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{C}', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{P1}', :t, 'moco', 'p1', '{C}', 'Synthetic P1'),
  ('{P2}', :t, 'moco', 'p2', '{C}', 'Synthetic P2');
INSERT INTO core.person (id, tenant_id, name)
  VALUES ('{A}', :t, 'Person A'), ('{B}', :t, 'Person B');
INSERT INTO core.team (id, tenant_id, name) VALUES ('{TEAM}', :t, 'Synthetic Team');
INSERT INTO core.team_member (tenant_id, team_id, person_id) VALUES
  (:t, '{TEAM}', '{A}'), (:t, '{TEAM}', '{B}');
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable) VALUES
  (:t, 'moco', 't1', '{A}', '{P1}', '2026-01-05', 8, true),
  (:t, 'moco', 't2', '{A}', '{P1}', '2026-01-06', 4, true),
  (:t, 'moco', 't3', '{A}', '{P2}', '2026-01-06', 2, false),
  (:t, 'moco', 't4', '{B}', '{P1}', '2026-01-05', 4, true),
  (:t, 'moco', 't5', '{B}', '{P2}', '2026-01-07', 2, false),
  (:t, 'moco', 't6', '{A}', '{P1}', '2026-02-02', 10, true);
INSERT INTO core.sprint (id, tenant_id, source, source_id, project_id, name, start_date, end_date)
  VALUES ('{S1}', :t, 'jira', 's1', '{P1}', 'Sprint 1', '2026-01-27', '2026-02-10');
INSERT INTO core.issue (tenant_id, source, source_id, project_id, sprint_id, issue_key,
  issue_type, status, created_at, resolved_at) VALUES
  (:t, 'jira', 'i1', '{P1}', '{S1}', 'P1-1', 'Story', 'Done', '2026-01-27', '2026-02-05'),
  (:t, 'jira', 'i2', '{P1}', '{S1}', 'P1-2', 'Story', 'Open', '2026-01-27', NULL),
  (:t, 'jira', 'i3', '{P1}', '{S1}', 'P1-3', 'Bug', 'Open', '2026-01-28', NULL),
  (:t, 'jira', 'i4', '{P1}', NULL, 'P1-4', 'bug', 'Open', '2026-02-10', NULL);
INSERT INTO core.company (id, tenant_id, source, source_id, name, client_id)
  VALUES ('{CO}', :t, 'hubspot', 'co1', 'Synthetic Company', '{C}');
INSERT INTO core.deal (tenant_id, source, source_id, company_id, name, pipeline, stage, status,
  amount) VALUES
  (:t, 'hubspot', 'd1', '{CO}', 'Deal 1', 'sales', 'qualified', 'open', 1000),
  (:t, 'hubspot', 'd2', '{CO}', 'Deal 2', 'sales', 'qualified', 'open', 500),
  (:t, 'hubspot', 'd3', '{CO}', 'Deal 3', 'sales', 'won', 'won', 2000),
  (:t, 'hubspot', 'd4', NULL, 'Deal 4', 'sales', 'qualified', 'open', 300)
"""
# Another tenant with one record of each kind.
_SEED_OTHER = """
INSERT INTO core.person (id, tenant_id, name) VALUES ('{OC}', :o, 'Other Person');
INSERT INTO core.project (id, tenant_id, source, source_id, name)
  VALUES ('{OP}', :o, 'jira', 'p1', 'Other Project');
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable)
  VALUES (:o, 'moco', 't1', '{OC}', '{OP}', '2026-01-05', 5, true);
INSERT INTO core.issue (tenant_id, source, source_id, project_id, issue_key, issue_type, status,
  created_at) VALUES (:o, 'jira', 'i1', '{OP}', 'O-1', 'Bug', 'Open', '2026-02-01');
INSERT INTO core.deal (tenant_id, source, source_id, name, stage, status, amount)
  VALUES (:o, 'hubspot', 'd1', 'Other Deal', 'qualified', 'open', 700)
"""
_IDS = {"C": C, "P1": P1, "P2": P2, "A": A, "B": B, "TEAM": TEAM, "S1": S1, "CO": CO, "OC": OC,
        "OP": OP}  # fmt: skip
_CLEAN = (
    "curated.agg_hours_daily", "curated.agg_capacity_daily", "curated.agg_issue_daily",
    "core.deal", "core.company", "core.issue", "core.sprint", "core.time_entry",
    "core.team_member", "core.team", "core.person", "core.project", "core.client",
)  # fmt: skip


def _fill(sql: str) -> list[str]:
    return [s for s in sql.format(**_IDS).split(";") if s.strip()]


@pytest.fixture
async def drill_db(migrated_url: str) -> AsyncIterator[str]:  # noqa: F811
    owner = create_engine(migrated_url)

    def wipe() -> None:
        with owner.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    wipe()
    with owner.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": T})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": OTHER})
    worker = create_async_engine(role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    for tenant in (T, OTHER):
        await run_job(worker, tenant, lambda s: refresh_hours(s, AS_OF))
        await run_job(worker, tenant, lambda s: refresh_issues(s, AS_OF))
    await worker.dispose()
    yield migrated_url
    wipe()
    owner.dispose()


@pytest.fixture
async def client(drill_db: str) -> AsyncIterator[httpx.AsyncClient]:
    async with http_client(drill_db) as http:
        yield http


async def _kpi(client: httpx.AsyncClient, query: dict[str, Any], filters: dict[str, Any]) -> Any:
    body = {"items": [{"widgetId": "w", "query": query}], "globalFilters": filters}
    return (await client.post("/api/query", json=body)).json()["results"][0]["rows"]


async def _drill(
    client: httpx.AsyncClient,
    query: dict[str, Any],
    selected: str | None = None,
    filters: dict[str, Any] | None = None,
) -> httpx.Response:
    body: dict[str, Any] = {"query": query, "globalFilters": filters or {}}
    if selected is not None:
        body["selected"] = selected
    return await client.post("/api/query/drilldown", json=body)


def _records(response: httpx.Response) -> list[dict[str, Any]]:
    data = response.json()
    names = [c["name"] for c in data["columns"]]
    return [dict(zip(names, row, strict=True)) for row in data["rows"]]


@pytest.mark.req("REQ-028")
@pytest.mark.parametrize(
    ("dimension", "selected", "time_range", "booked", "billable"),
    [
        ("client", C, None, 30, 26),
        ("client", C, "2026-01", 20, 16),
        ("person", A, None, 24, 22),
        ("team", TEAM, "2026-01/2026-02", 30, 26),
        ("project", P2, None, 4, 0),
    ],
)
async def test_req028_time_entries_sum_to_the_hours_kpi(
    client: httpx.AsyncClient,
    dimension: str,
    selected: str,
    time_range: str | None,
    booked: int,
    billable: int,
) -> None:
    query: dict[str, Any] = {"metric": "hours", "dimensions": [dimension]}
    if time_range:
        query["time_range"] = time_range

    response = await _drill(client, query, selected)

    assert response.status_code == 200
    records = _records(response)
    assert sum(r["hours"] for r in records) == booked
    assert sum(r["hours"] for r in records if r["billable"]) == billable
    kpi = {row[0]: row[1:] for row in await _kpi(client, query, {})}
    assert kpi[selected] == [booked, billable]
    assert response.json()["truncated"] is False
    assert all(r["client_id"] == C for r in records)
    assert ("person_id" in records[0]) == (dimension in ("person", "team"))


@pytest.mark.req("REQ-028")
async def test_req028_global_filters_apply_to_the_records_as_to_the_kpi(
    client: httpx.AsyncClient,
) -> None:
    query = {"metric": "hours", "filters": {"client": C}}
    filters = {"dateFrom": "2026-02-01", "dateTo": "2026-02-28"}

    records = _records(await _drill(client, query, None, filters))

    assert await _kpi(client, query, filters) == [[10.0, 10.0]]
    assert sum(r["hours"] for r in records) == 10


@pytest.mark.req("REQ-028")
async def test_req028_issues_match_the_delivery_health_kpi(client: httpx.AsyncClient) -> None:
    query = {"metric": "delivery_health", "dimensions": ["project"]}

    records = _records(await _drill(client, query, P1))

    kpi = (await _kpi(client, query, {}))[0]
    assert kpi[0] == P1
    assert sum(r["is_bug"] for r in records) == kpi[3]  # open_bugs
    assert [r["issue_key"] for r in records] == ["P1-4", "P1-3", "P1-2"]
    assert sum(r["is_overdue"] for r in records) == 2  # P1-2 and P1-3 sit in the ended sprint
    assert all(r["client_id"] == C for r in records)


@pytest.mark.req("REQ-028")
async def test_req028_deals_match_the_pipeline_kpi(client: httpx.AsyncClient) -> None:
    query = {"metric": "pipeline"}

    records = _records(await _drill(client, query))

    assert [row[0] for row in await _kpi(client, query, {})] == [len(records)]
    assert sorted(r["deal_name"] for r in records) == ["Deal 1", "Deal 2", "Deal 3", "Deal 4"]
    assert sum(r["client_id"] == C for r in records) == 3


@pytest.mark.req("REQ-028")
async def test_req028_a_second_tenant_sees_none_of_the_records(drill_db: str) -> None:
    async with http_client(drill_db, tenant=OTHER) as other:
        own = _records(await _drill(other, {"metric": "hours"}))
        foreign = await _drill(other, {"metric": "hours", "dimensions": ["client"]}, C)
        issues = _records(
            await _drill(other, {"metric": "delivery_health", "dimensions": ["project"]}, P1)
        )
        deals = _records(await _drill(other, {"metric": "pipeline"}))
        people = await _drill(other, {"metric": "hours", "dimensions": ["person"]}, A)

    assert [r["hours"] for r in own] == [5]
    assert foreign.json()["rows"] == []
    assert issues == []
    assert [r["deal_name"] for r in deals] == ["Other Deal"]
    assert people.json()["rows"] == []


@pytest.mark.req("REQ-028")
async def test_req028_a_role_without_access_gets_403(drill_db: str) -> None:
    async with http_client(drill_db, roles=("admin",)) as admin:
        response = await _drill(admin, {"metric": "hours"})

    assert response.status_code == 403


@pytest.mark.req("REQ-028")
@pytest.mark.parametrize(
    ("query", "selected"),
    [
        ({"metric": "utilization"}, None),
        ({"metric": "unknown_metric"}, None),
        ({"metric": "hours", "dimensions": ["invoice"]}, C),
        ({"metric": "hours", "dimensions": ["client"]}, None),
        ({"metric": "hours"}, C),
        ({"metric": "delivery_health", "dimensions": ["person"]}, A),
        ({"dataset": "00000000-0000-0000-0000-000000000099"}, None),
    ],
)
async def test_req028_a_spec_outside_the_allowlist_gets_422(
    client: httpx.AsyncClient, query: dict[str, Any], selected: str | None
) -> None:
    assert (await _drill(client, query, selected)).status_code == 422


@pytest.mark.req("REQ-028")
async def test_req028_a_selected_value_that_is_no_uuid_gets_422(client: httpx.AsyncClient) -> None:
    body = {"query": {"metric": "hours", "dimensions": ["client"]}, "selected": "x'; DROP"}

    assert (await client.post("/api/query/drilldown", json=body)).status_code == 422


@pytest.mark.req("REQ-028")
async def test_req028_rows_are_capped_and_flagged(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drilldown, "MAX_ROWS", 4)

    data = (await _drill(client, {"metric": "hours"})).json()

    assert len(data["rows"]) == 4
    assert data["truncated"] is True
    assert data["rowLimit"] == 4
