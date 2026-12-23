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
INSERT INTO core.deal (tenant_id, source, source_id, company_id, owner_id, name, pipeline, stage,
  stage_label, stage_position, status, amount) VALUES
  (:t, 'hubspot', 'd1', '{CO}', '{A}', 'Deal 1', 'sales', 'qual', 'Qualified', 1, 'open', 1000),
  (:t, 'hubspot', 'd2', '{CO}', '{A}', 'Deal 2', 'sales', 'qual', 'Qualified', 1, 'open', 500),
  (:t, 'hubspot', 'd3', '{CO}', '{B}', 'Deal 3', 'sales', 'won', 'Closed won', 2, 'won', 2000),
  (:t, 'hubspot', 'd4', NULL, NULL, 'Deal 4', 'sales', 'zero', 'Zero stage', 0, 'open', 300)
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


async def _result(client: httpx.AsyncClient, query: dict[str, Any], filters: dict[str, Any]) -> Any:
    body = {"items": [{"widgetId": "w", "query": query}], "globalFilters": filters}
    return (await client.post("/api/query", json=body)).json()["results"][0]


async def _kpi(client: httpx.AsyncClient, query: dict[str, Any], filters: dict[str, Any]) -> Any:
    return (await _result(client, query, filters))["rows"]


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
    ("dimension", "selected", "name", "time_range", "hours"),
    [
        ("client", C, "Synthetic Client", None, 30),
        ("client", C, "Synthetic Client", "2026-01", 20),
        ("person", A, "Person A", None, 24),
        ("team", TEAM, "Synthetic Team", "2026-01/2026-02", 30),
        ("project", P2, "Synthetic P2", None, 4),
    ],
)
async def test_req028_time_entries_sum_to_the_hours_kpi(
    client: httpx.AsyncClient,
    dimension: str,
    selected: str,
    name: str,
    time_range: str | None,
    hours: int,
) -> None:
    query: dict[str, Any] = {"metric": "hours", "dimensions": [dimension]}
    if time_range:
        query["time_range"] = time_range

    response = await _drill(client, query, selected)

    assert response.status_code == 200
    records = _records(response)
    assert sum(r["hours"] for r in records) == hours
    # The widget row shows the name; its key is the ID that opens these records.
    result = await _result(client, query, {})
    by_key = dict(zip(result["rowKeys"], result["rows"], strict=True))
    assert by_key[selected] == [name, hours]
    assert response.json()["truncated"] is False
    # A record holds names that a person can read, and no ID.
    assert list(records[0]) == ["entry_date", "person_name", "team_names", "project_name", "hours"]
    assert {r["team_names"] for r in records} == {"Synthetic Team"}
    assert {r["person_name"] for r in records} <= {"Person A", "Person B"}
    assert {r["project_name"] for r in records} <= {"Synthetic P1", "Synthetic P2"}


@pytest.mark.req("REQ-028")
async def test_req028_billable_ratio_records_say_which_entry_is_billable(
    client: httpx.AsyncClient,
) -> None:
    records = _records(await _drill(client, {"metric": "billable_ratio"}))

    assert sum(r["hours"] for r in records) == 30
    assert sum(r["hours"] for r in records if r["billable"]) == 26


@pytest.mark.req("REQ-028")
async def test_req028_a_person_in_no_team_shows_no_team_in_the_records(
    client: httpx.AsyncClient, drill_db: str
) -> None:
    owner = create_engine(drill_db)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM core.team_member WHERE person_id = :b"), {"b": B})
    owner.dispose()

    records = _records(await _drill(client, {"metric": "hours", "dimensions": ["person"]}, B))

    assert {r["team_names"] for r in records} == {"No team"}
    assert sum(r["hours"] for r in records) == 6


@pytest.mark.req("REQ-028")
async def test_req028_global_filters_apply_to_the_records_as_to_the_kpi(
    client: httpx.AsyncClient,
) -> None:
    query = {"metric": "hours", "filters": {"client": C}}
    filters = {"dateFrom": "2026-02-01", "dateTo": "2026-02-28"}

    records = _records(await _drill(client, query, None, filters))

    assert await _kpi(client, query, filters) == [[10.0]]
    assert sum(r["hours"] for r in records) == 10


@pytest.mark.req("REQ-028")
async def test_req028_a_date_filter_of_one_day_gives_the_records_of_that_day(
    client: httpx.AsyncClient,
) -> None:
    query = {"metric": "hours"}
    filters = {"dateFrom": "2026-01-06", "dateTo": "2026-01-06"}

    records = _records(await _drill(client, query, None, filters))

    assert await _kpi(client, query, filters) == [[6.0]]  # 4 h and 2 h on 6 January
    assert [r["entry_date"] for r in records] == ["2026-01-06", "2026-01-06"]
    assert sum(r["hours"] for r in records) == 6


@pytest.mark.req("REQ-028")
async def test_req028_issues_match_the_delivery_health_kpi(client: httpx.AsyncClient) -> None:
    query = {"metric": "delivery_health", "dimensions": ["project"]}

    records = _records(await _drill(client, query, P1))

    result = await _result(client, query, {})
    kpi = result["rows"][0]
    # The table shows the name of the project; its ID is the row key that opens the records.
    assert (kpi[0], result["rowKeys"][0]) == ("Synthetic P1", P1)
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
    assert sum(r["company_name"] == "Synthetic Company" for r in records) == 3
    # A deal shows names. Its one ID is the client of its company, for the Client 360 link.
    assert list(records[0]) == [
        "deal_name",
        "stage_name",
        "status",
        "amount",
        "close_date",
        "owner_name",
        "company_name",
        "client_id",
    ]
    assert sum(r["client_id"] == C for r in records) == 3


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_open_deals_and_their_value_per_stage_keep_the_pipeline_order(
    client: httpx.AsyncClient,
) -> None:
    per_stage = await _result(client, {"metric": "open_deals", "dimensions": ["stage"]}, {})

    assert per_stage["columns"] == [
        {"name": "stage", "type": "string"},
        {"name": "open_deals", "type": "number"},
    ]
    # The order of the pipeline, not of the alphabet; the won deal is not open.
    assert per_stage["rows"] == [["Zero stage", 1], ["Qualified", 2]]
    assert all(per_stage["rowKeys"])
    value = await _kpi(client, {"metric": "open_deal_value", "dimensions": ["stage"]}, {})
    assert value == [["Zero stage", 300], ["Qualified", 1500]]
    assert await _kpi(client, {"metric": "open_deals"}, {}) == [[3]]
    assert await _kpi(client, {"metric": "open_deal_value"}, {}) == [[1800]]
    assert await _kpi(client, {"metric": "pipeline", "dimensions": ["stage"]}, {}) == [
        ["Zero stage", 1],
        ["Qualified", 2],
        ["Closed won", 1],
    ]


@pytest.mark.req("REQ-025")
async def test_req025_a_table_sort_replaces_the_pipeline_order(client: httpx.AsyncClient) -> None:
    item = {
        "widgetId": "w",
        "query": {"metric": "open_deals", "dimensions": ["stage"]},
        "table": {"page": 1, "pageSize": 10, "sort": {"column": "open_deals", "direction": "desc"}},
    }
    paged = {**item, "table": {"page": 1, "pageSize": 10}}

    response = await client.post("/api/query", json={"items": [item, {**paged, "widgetId": "p"}]})

    sorted_rows, pipeline_rows = (r["rows"] for r in response.json()["results"])
    assert sorted_rows == [["Qualified", 2], ["Zero stage", 1]]
    assert pipeline_rows == [["Zero stage", 1], ["Qualified", 2]]


@pytest.mark.req("REQ-019")
async def test_req019_deals_per_owner_show_the_person_name_and_the_four_figures(
    client: httpx.AsyncClient,
) -> None:
    result = await _result(client, {"metric": "deals_by_status", "dimensions": ["person"]}, {})

    assert [c["name"] for c in result["columns"]] == [
        "person",
        "open_deals",
        "won_deals",
        "lost_deals",
        "open_deal_value",
    ]
    assert result["rows"] == [
        ["No person", 1, 0, 0, 300],
        ["Person A", 2, 0, 0, 1500],
        ["Person B", 0, 1, 0, 0],
    ]
    assert result["rowKeys"] == [None, A, B]


@pytest.mark.req("REQ-028")
async def test_req028_the_deals_of_a_stage_and_of_an_owner_match_the_widget_value(
    client: httpx.AsyncClient,
) -> None:
    query = {"metric": "open_deals", "dimensions": ["stage"]}
    result = await _result(client, query, {})
    qualified = result["rowKeys"][1]

    of_stage = _records(await _drill(client, query, qualified))
    all_open = _records(await _drill(client, {"metric": "open_deal_value"}))
    of_owner = _records(
        await _drill(client, {"metric": "deals_by_status", "dimensions": ["person"]}, B)
    )

    assert sorted((r["deal_name"], r["stage_name"], r["owner_name"]) for r in of_stage) == [
        ("Deal 1", "Qualified", "Person A"),
        ("Deal 2", "Qualified", "Person A"),
    ]
    assert len(of_stage) == result["rows"][1][1]
    assert sorted(r["deal_name"] for r in all_open) == ["Deal 1", "Deal 2", "Deal 4"]
    assert sum(r["amount"] for r in all_open) == 1800
    assert [(r["deal_name"], r["status"]) for r in of_owner] == [("Deal 3", "won")]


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


@pytest.mark.req("REQ-024")
@pytest.mark.req("REQ-025")
async def test_req024_stages_with_one_position_sort_by_name_and_the_export_keeps_the_order(
    client: httpx.AsyncClient, drill_db: str
) -> None:
    owner = create_engine(drill_db)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.deal (tenant_id, source, source_id, name, pipeline, stage,"
                " stage_label, stage_position, status) VALUES"
                " (:t, 'hubspot', 'd5', 'Deal 5', 'sales', 's-b', 'Beta', 1, 'open'),"
                " (:t, 'hubspot', 'd6', 'Deal 6', 'sales', 's-a', 'Alpha', 1, 'open'),"
                " (:t, 'hubspot', 'd7', 'Deal 7', 'sales', 's-n', 'No order', NULL, 'open')"
            ),
            {"t": T},
        )
    owner.dispose()
    query = {"metric": "open_deals", "dimensions": ["stage"]}

    rows = await _kpi(client, query, {})
    export = await client.post("/api/query/export", json={"query": query})

    # The position first, then the name. A stage without a position comes last.
    expected = [["Zero stage", 1], ["Alpha", 1], ["Beta", 1], ["Qualified", 2], ["No order", 1]]
    assert rows == expected
    # The file holds the columns of the table only: no key and no position.
    lines = [line for line in export.text.split("\r\n") if line]
    assert lines == ["stage,open_deals", *(f"{name},{count}" for name, count in expected)]
