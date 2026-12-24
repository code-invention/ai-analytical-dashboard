"""The metric project_overview on curated.v_project_360 (AIAD-537); synthetic data."""

# ruff: noqa: F811

from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text

from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_delivery import _as_role
from metrics.test_query_api import http_client

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
A1, A2, A3, OA = (f"00000000-0000-0000-0000-0000000360a{n}" for n in (1, 2, 3, 9))
MP, JP1, JP2, MP2, OJ = (f"00000000-0000-0000-0000-0000000360b{n}" for n in (1, 2, 3, 4, 9))
AP1, AP2 = (f"00000000-0000-0000-0000-0000000360c{n}" for n in (1, 2))
PERSON = "00000000-0000-0000-0000-0000000360d1"
_TODAY = "(now() AT TIME ZONE 'Europe/Berlin')::date"
_TABLES = (
    "curated.agg_issue_daily",
    "core.work_item_project",
    "core.work_item",
    "core.time_entry",
    "core.link_suggestion",
    "core.source_ref",
    "core.project",
    "core.person",
)
_QUERY = {"metric": "project_overview", "dimensions": ["project"]}
_FIGURES = ("hours_30d", "open_issues", "overdue_issues", "open_tasks", "overdue_tasks")

# Portal links to two MOCO projects, one Jira project and two Asana projects. Website links to a
# Jira project without issues. "No links" has a link suggestion only. The entry of 30 days ago
# is outside the 30 days. The Jira figures are the ones of the latest day. The task w2 is in
# both Asana projects of Portal.
_SEED = f"""
INSERT INTO core.person (id, tenant_id, name) VALUES ('{PERSON}', :t, 'Person A');
INSERT INTO core.project (id, tenant_id, source, source_id, name) VALUES
  ('{A1}', :t, 'aiad', 'a1', 'Portal'), ('{A2}', :t, 'aiad', 'a2', 'Website'),
  ('{A3}', :t, 'aiad', 'a3', 'No links'), ('{MP}', :t, 'moco', 'm1', 'Portal in MOCO'),
  ('{JP1}', :t, 'jira', 'j1', 'PORTAL'), ('{JP2}', :t, 'jira', 'j2', 'WEB'),
  ('{AP1}', :t, 'asana', 's1', 'Portal launch'), ('{AP2}', :t, 'asana', 's2', 'Portal support'),
  ('{MP2}', :t, 'moco', 'm2', 'Portal support in MOCO'),
  ('{OA}', :o, 'aiad', 'a1', 'Other Portal'), ('{OJ}', :o, 'jira', 'j1', 'OTHER');
INSERT INTO core.source_ref (tenant_id, source, source_id, entity_type, entity_id) VALUES
  (:t, 'moco', 'm1', 'project', '{A1}'), (:t, 'jira', 'j1', 'project', '{A1}'),
  (:t, 'moco', 'm2', 'project', '{A1}'),
  (:t, 'asana', 's1', 'project', '{A1}'), (:t, 'asana', 's2', 'project', '{A1}'),
  (:t, 'jira', 'j2', 'project', '{A2}'), (:o, 'jira', 'j1', 'project', '{OA}');
INSERT INTO core.link_suggestion
  (tenant_id, source, source_id, entity_type, entity_id, confidence, reason)
  VALUES (:t, 'jira', 'j2', 'project', '{A3}', 0.9, 'name');
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable) VALUES
  (:t, 'moco', 'e1', '{PERSON}', '{MP}', {_TODAY}, 5, true),
  (:t, 'moco', 'e2', '{PERSON}', '{MP}', {_TODAY} - 29, 3, false),
  (:t, 'moco', 'e3', '{PERSON}', '{MP}', {_TODAY} - 30, 8, true),
  (:t, 'moco', 'e4', '{PERSON}', '{MP2}', {_TODAY} - 1, 2, true);
INSERT INTO curated.agg_issue_daily
  (tenant_id, day, project_id, open_issues, overdue_issues, open_bugs, open_bug_age_days_sum)
  VALUES (:t, current_date - 1, '{JP1}', 9, 4, 0, 0), (:t, current_date, '{JP1}', 7, 2, 0, 0),
  (:o, current_date, '{OJ}', 50, 40, 0, 0);
INSERT INTO core.work_item (tenant_id, source, source_id, completed, due_date) VALUES
  (:t, 'asana', 'w1', false, {_TODAY} - 2), (:t, 'asana', 'w2', false, NULL),
  (:t, 'asana', 'w3', true, NULL), (:t, 'asana', 'w4', false, NULL);
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, p.id FROM core.work_item w JOIN core.project p
    ON p.tenant_id = w.tenant_id AND (w.source_id, p.source_id) IN
      (('w1', 's1'), ('w2', 's1'), ('w3', 's1'), ('w4', 's2'), ('w2', 's2'))
  WHERE w.tenant_id = :t
"""  # noqa: S608


@pytest.fixture
def overview_db(migrated_url: str) -> Iterator[str]:
    owner = create_engine(migrated_url)

    def wipe() -> None:
        with owner.begin() as conn:
            for table in _TABLES:
                conn.execute(
                    text(f"DELETE FROM {table} WHERE tenant_id IN (:t, :o)"),  # noqa: S608
                    {"t": T, "o": OTHER},
                )

    wipe()
    with owner.begin() as conn:
        for statement in _SEED.split(";"):
            conn.execute(text(statement), {"t": T, "o": OTHER})
    yield migrated_url
    wipe()
    owner.dispose()


@pytest.fixture
async def client(overview_db: str) -> AsyncIterator[httpx.AsyncClient]:
    async with http_client(overview_db) as http:
        yield http


def _batch(query: dict[str, Any]) -> dict[str, Any]:
    return {"items": [{"widgetId": "w", "query": query}], "globalFilters": {}}


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_each_aiad_project_shows_the_figures_of_its_linked_apps(
    client: httpx.AsyncClient,
) -> None:
    result = (await client.post("/api/query", json=_batch(_QUERY))).json()["results"][0]

    assert [c["name"] for c in result["columns"]] == ["project", *_FIGURES]
    # Website has a Jira link only, so its MOCO and Asana figures are empty. A project with a
    # link suggestion and no confirmed link has no row. Portal has the hours of its two MOCO
    # projects, and three open tasks: the task of both Asana projects counts once.
    assert result["rows"] == [
        ["Portal", 10, 7, 2, 3, 1],
        ["Website", None, 0, 0, None, None],
    ]
    assert result["rowKeys"] == [A1, A2]
    assert [f["source"] for f in result["freshness"]] == ["moco", "jira", "asana"]


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    "query",
    [
        {"metric": "project_overview"},
        {"metric": "project_overview", "dimensions": ["client"]},
        {**_QUERY, "time_range": "2026-01"},
        {**_QUERY, "filters": {"project": A1}},
    ],
)
async def test_req024_the_metric_takes_the_project_dimension_and_nothing_else(
    client: httpx.AsyncClient, query: dict[str, Any]
) -> None:
    # A source project can link to two AIAD projects, so the rows have no total.
    response = await client.post("/api/query", json=_batch(query))

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.req("REQ-028")
async def test_req028_the_records_of_a_project_are_its_apps_with_their_linked_projects(
    client: httpx.AsyncClient,
) -> None:
    body = {"query": _QUERY, "globalFilters": {}, "selected": A1}
    data = (await client.post("/api/query/drilldown", json=body)).json()
    names = [c["name"] for c in data["columns"]]
    records = [dict(zip(names, row, strict=True)) for row in data["rows"]]

    assert [(r["source"], r["source_project_names"]) for r in records] == [
        ("asana", "Portal launch, Portal support"),
        ("jira", "PORTAL"),
        ("moco", "Portal in MOCO, Portal support in MOCO"),
    ]
    # A record has the figures of its app only, and the records sum to the row of the widget.
    assert [records[1][name] for name in _FIGURES] == [None, 7, 2, None, None]
    assert [sum(r[name] or 0 for r in records) for name in _FIGURES] == [10, 7, 2, 3, 1]


@pytest.mark.req("REQ-053")
async def test_req053_a_user_of_another_tenant_sees_the_projects_of_that_tenant_only(
    overview_db: str,
) -> None:
    async with http_client(overview_db, tenant=OTHER) as http:
        result = (await http.post("/api/query", json=_batch(_QUERY))).json()["results"][0]

    assert result["rows"] == [["Other Portal", None, 50, 40, None, None]]


@pytest.mark.req("REQ-053")
@pytest.mark.req("REQ-066")
def test_req066_the_view_shows_rows_to_the_management_of_the_tenant_only(overview_db: str) -> None:
    engine = create_engine(overview_db)

    def visible(role: str, tenant: str, roles: str) -> int:
        with engine.connect() as conn:
            _as_role(conn, role, tenant, roles)
            count = conn.execute(text("SELECT count(*) FROM curated.v_project_360")).scalar_one()
        return int(count)

    assert visible("aiad_app", T, "management") == 4
    assert visible("aiad_ai", T, "management") == 4
    assert visible("aiad_app", OTHER, "management") == 1
    assert visible("aiad_app", T, "admin") == 0
    assert visible("aiad_app", T, "") == 0
    engine.dispose()
