"""Absence days and Notion projects as metrics, with their drill-down (AIAD-534); synthetic data."""

# ruff: noqa: F811

from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_delivery import _as_role
from metrics.test_query_api import http_client

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
ANA = "00000000-0000-0000-0000-0000000ab501"
BEN = "00000000-0000-0000-0000-0000000ab502"
CAM = "00000000-0000-0000-0000-0000000ab503"
OTHER_PERSON = "00000000-0000-0000-0000-0000000ab509"
TEAM = "00000000-0000-0000-0000-0000000ab5a1"
CLIENT = "00000000-0000-0000-0000-0000000ab5c1"
_TABLES = (
    "core.absence",
    "core.team_member",
    "core.team",
    "core.person",
    "core.project",
    "core.client",
)

# Ana: 2 days in March and 1 day in April, with one day stored twice. Ben: a range of 3 days in
# March. Cam: 1 day in March, and Cam is in no team. Ana and Ben are in the team.
_SEED = f"""
INSERT INTO core.person (id, tenant_id, name) VALUES
  ('{ANA}', :t, 'Ana Synthetic'), ('{BEN}', :t, 'Ben Synthetic'), ('{CAM}', :t, 'Cam Synthetic');
INSERT INTO core.person (id, tenant_id, name) VALUES ('{OTHER_PERSON}', :o, 'Other Synthetic');
INSERT INTO core.team (id, tenant_id, name) VALUES ('{TEAM}', :t, 'Delivery');
INSERT INTO core.team_member (tenant_id, team_id, person_id) VALUES
  (:t, '{TEAM}', '{ANA}'), (:t, '{TEAM}', '{BEN}');
INSERT INTO core.absence (tenant_id, source, source_id, person_id, starts_on, ends_on) VALUES
  (:t, 'moco', 'a1', '{ANA}', '2026-03-02', '2026-03-02'),
  (:t, 'moco', 'a2', '{ANA}', '2026-03-03', '2026-03-03'),
  (:t, 'moco', 'a3', '{ANA}', '2026-03-03', '2026-03-03'),
  (:t, 'moco', 'a4', '{ANA}', '2026-04-01', '2026-04-01'),
  (:t, 'moco', 'a5', '{BEN}', '2026-03-09', '2026-03-11'),
  (:t, 'moco', 'a6', '{CAM}', '2026-03-20', '2026-03-20');
INSERT INTO core.absence (tenant_id, source, source_id, person_id, starts_on, ends_on) VALUES
  (:o, 'moco', 'o1', '{OTHER_PERSON}', '2026-03-02', '2026-03-02');
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{CLIENT}', :t, 'notion', 'c1', 'Synthetic Client');
INSERT INTO core.project (tenant_id, source, source_id, name, status, client_id, start_date)
VALUES
  (:t, 'notion', 'n1', 'Notion Alpha', 'Active', '{CLIENT}', '2026-01-05'),
  (:t, 'notion', 'n2', 'Notion Beta', 'Active', NULL, NULL),
  (:t, 'notion', 'n3', 'Notion Gamma', 'Done', '{CLIENT}', NULL),
  (:t, 'notion', 'n4', 'Notion Delta', NULL, NULL, NULL),
  (:t, 'asana', 'x1', 'Asana Project', 'active', NULL, NULL);
INSERT INTO core.project (tenant_id, source, source_id, name, status)
  VALUES (:o, 'notion', 'n9', 'Other Notion', 'Active')
"""  # noqa: S608


@pytest.fixture
def seeded(migrated_url: str) -> Iterator[str]:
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
async def client(seeded: str) -> AsyncIterator[httpx.AsyncClient]:
    async with http_client(seeded) as http:
        yield http


async def _post(
    client: httpx.AsyncClient, query: dict[str, Any], filters: dict[str, Any] | None = None
) -> httpx.Response:
    body = {"items": [{"widgetId": "w", "query": query}], "globalFilters": filters or {}}
    return await client.post("/api/query", json=body)


async def _result(
    client: httpx.AsyncClient, query: dict[str, Any], filters: dict[str, Any] | None = None
) -> Any:
    return (await _post(client, query, filters)).json()["results"][0]


async def _records(
    client: httpx.AsyncClient,
    query: dict[str, Any],
    selected: str | None = None,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    body: dict[str, Any] = {"query": query, "globalFilters": filters or {}}
    if selected is not None:
        body["selected"] = selected
    data = (await client.post("/api/query/drilldown", json=body)).json()
    names = [c["name"] for c in data["columns"]]
    return [dict(zip(names, row, strict=True)) for row in data["rows"]]


MARCH = {"metric": "absence_days", "time_range": "2026-03"}


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_absence_days_count_each_person_and_day_once(
    client: httpx.AsyncClient,
) -> None:
    # Ana 2 (a day stored twice is one day), Ben 3 (a range counts each of its days), Cam 1.
    assert (await _result(client, MARCH))["rows"] == [[6]]
    assert (await _result(client, {"metric": "absence_days"}))["rows"] == [[7]]
    per_person = await _result(client, {**MARCH, "dimensions": ["person"]})
    assert per_person["rows"] == [["Ana Synthetic", 2], ["Ben Synthetic", 3], ["Cam Synthetic", 1]]
    assert per_person["rowKeys"] == [ANA, BEN, CAM]


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-027")
async def test_req027_absence_days_follow_the_team_the_date_filter_and_a_person_filter(
    client: httpx.AsyncClient,
) -> None:
    per_team = await _result(client, {**MARCH, "dimensions": ["team"]})
    # A person in no team has a row without a key, so no absence day is missing.
    assert per_team["rows"] == [["Delivery", 5], ["No team", 1]]
    assert per_team["rowKeys"] == [TEAM, None]
    days = {"dateFrom": "2026-03-03", "dateTo": "2026-03-10"}
    assert (await _result(client, {"metric": "absence_days"}, days))["rows"] == [[3]]
    of_ben = {"metric": "absence_days", "filters": {"person": [BEN]}}
    assert (await _result(client, of_ben))["rows"] == [[3]]
    # An absence has no client: the client filter of a dashboard does not apply, and says so.
    with_client = await _result(client, MARCH, {"clientIds": [CLIENT]})
    assert with_client["rows"] == [[6]]
    assert with_client["filterNotes"] == ["filter_not_applicable:client"]


@pytest.mark.req("REQ-019")
async def test_req019_absence_days_take_the_person_or_the_team_only(
    client: httpx.AsyncClient,
) -> None:
    for query in (
        {"metric": "absence_days", "dimensions": ["project"]},
        {"metric": "absence_days", "dimensions": ["client"]},
        {"metric": "absence_days", "filters": {"project": [CLIENT]}},
    ):
        assert (await _post(client, query)).status_code == 422
    # The hours metrics keep their four dimensions.
    assert (await _post(client, {"metric": "hours", "dimensions": ["project"]})).status_code == 200


@pytest.mark.req("REQ-028")
async def test_req028_the_records_of_absence_days_are_the_days_with_names(
    client: httpx.AsyncClient,
) -> None:
    of_team = await _records(client, {**MARCH, "dimensions": ["team"]}, TEAM)

    assert list(of_team[0]) == ["day", "person_name", "team_names"]
    assert [(r["day"], r["person_name"]) for r in of_team] == [
        ("2026-03-11", "Ben Synthetic"),
        ("2026-03-10", "Ben Synthetic"),
        ("2026-03-09", "Ben Synthetic"),
        ("2026-03-03", "Ana Synthetic"),
        ("2026-03-02", "Ana Synthetic"),
    ]
    of_cam = await _records(client, {**MARCH, "dimensions": ["person"]}, CAM)
    assert of_cam == [
        {"day": "2026-03-20", "person_name": "Cam Synthetic", "team_names": "No team"}
    ]
    # The records sum to the figure of the same period.
    assert len(await _records(client, MARCH)) == 6


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_notion_projects_count_per_status_and_per_client(
    client: httpx.AsyncClient,
) -> None:
    # The Asana project of the tenant is not a Notion project.
    assert (await _result(client, {"metric": "notion_projects"}))["rows"] == [[4]]
    per_status = await _result(client, {"metric": "notion_projects", "dimensions": ["status"]})
    assert [c["name"] for c in per_status["columns"]] == ["status", "projects"]
    assert per_status["rows"] == [["Active", 2], ["Done", 1], ["No status", 1]]
    assert per_status["rowKeys"][2] is None
    per_client = await _result(client, {"metric": "notion_projects", "dimensions": ["client"]})
    assert per_client["rows"] == [["No client", 2], ["Synthetic Client", 2]]
    assert per_client["rowKeys"] == [None, CLIENT]
    for query in (
        {"metric": "notion_projects", "dimensions": ["person"]},
        {"metric": "notion_projects", "time_range": "2026-03"},
    ):
        assert (await _post(client, query)).status_code == 422


@pytest.mark.req("REQ-028")
async def test_req028_the_records_of_a_status_are_its_notion_projects(
    client: httpx.AsyncClient,
) -> None:
    per_status = await _result(client, {"metric": "notion_projects", "dimensions": ["status"]})
    active = per_status["rowKeys"][0]

    records = await _records(
        client, {"metric": "notion_projects", "dimensions": ["status"]}, active
    )

    assert records == [
        {
            "project_name": "Notion Alpha",
            "status_name": "Active",
            "client_name": "Synthetic Client",
            "start_date": "2026-01-05",
            "client_id": CLIENT,
        },
        {
            "project_name": "Notion Beta",
            "status_name": "Active",
            "client_name": None,
            "start_date": None,
            "client_id": None,
        },
    ]
    of_client = await _records(
        client, {"metric": "notion_projects", "dimensions": ["client"]}, CLIENT
    )
    assert [r["project_name"] for r in of_client] == ["Notion Alpha", "Notion Gamma"]
    assert len(await _records(client, {"metric": "notion_projects"})) == 4


def _visible(engine: Engine, view: str, role: str, tenant: str, roles: str) -> int:
    with engine.connect() as conn:
        _as_role(conn, role, tenant, roles)
        return int(conn.execute(text(f"SELECT count(*) FROM {view}")).scalar_one())  # noqa: S608


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-066")
@pytest.mark.parametrize(
    ("view", "own", "other"),
    [
        ("curated.v_absence_day", 7, 1),
        ("curated.v_absence_daily", 14, 2),
        ("curated.v_source_project", 5, 1),
    ],
)
def test_req066_the_views_show_only_the_tenant_rows_and_only_to_management(
    seeded: str, view: str, own: int, other: int
) -> None:
    engine = create_engine(seeded)
    assert _visible(engine, view, "aiad_app", T, "management") == own
    assert _visible(engine, view, "aiad_app", OTHER, "management") == other
    assert _visible(engine, view, "aiad_app", T, "admin") == 0
    assert _visible(engine, view, "aiad_app", T, "") == 0
    engine.dispose()


@pytest.mark.req("REQ-067")
@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("view", ["curated.v_absence_day", "curated.v_absence_daily"])
def test_req077_the_database_refuses_the_chat_role_on_an_absence_view(
    seeded: str, view: str
) -> None:
    engine = create_engine(seeded)
    with pytest.raises(DBAPIError, match="permission denied"):
        _visible(engine, view, "aiad_ai", T, "management")
    # The other curated views stay open for the chat role.
    assert _visible(engine, "curated.v_source_project", "aiad_ai", T, "management") == 5
    engine.dispose()


@pytest.mark.req("REQ-077")
def test_req077_the_absence_views_hold_dates_and_names_and_no_reason(seeded: str) -> None:
    engine = create_engine(seeded)
    with engine.connect() as conn:
        columns = conn.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.columns"
                " WHERE table_schema = 'curated' AND table_name LIKE 'v_absence%' ORDER BY 1, 2"
            )
        ).all()
    assert [tuple(c) for c in columns] == [
        ("v_absence_daily", "absence_days"),
        ("v_absence_daily", "day"),
        ("v_absence_daily", "dimension"),
        ("v_absence_daily", "dimension_id"),
        ("v_absence_daily", "dimension_name"),
        ("v_absence_daily", "tenant_id"),
        ("v_absence_day", "day"),
        ("v_absence_day", "person_id"),
        ("v_absence_day", "person_name"),
        ("v_absence_day", "team_ids"),
        ("v_absence_day", "team_names"),
        ("v_absence_day", "tenant_id"),
    ]
    engine.dispose()
