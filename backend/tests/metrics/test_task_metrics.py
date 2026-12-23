"""Asana task metrics and their drill-down on curated.v_work_item (AIAD-533); synthetic data."""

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
P1 = "00000000-0000-0000-0000-0000000a5a01"
P2 = "00000000-0000-0000-0000-0000000a5a02"
OP = "00000000-0000-0000-0000-0000000a5a09"
CLIENT = "00000000-0000-0000-0000-0000000a5ac1"
_TABLES = ("core.work_item_project", "core.work_item", "core.project", "core.client")

# w1 is overdue, w2 is in both projects, w3 is completed, w4 has no due date, w5 has no project.
_SEED = f"""
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{CLIENT}', :t, 'aiad', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, name, client_id) VALUES
  ('{P1}', :t, 'asana', '1001', 'Asana Alpha', '{CLIENT}'),
  ('{P2}', :t, 'asana', '1002', 'Asana Beta', NULL);
INSERT INTO core.work_item (tenant_id, source, source_id, kind, completed, completed_at, due_date)
VALUES
  (:t, 'asana', 'w1', 'default_task', false, NULL, current_date - 3),
  (:t, 'asana', 'w2', 'milestone', false, NULL, current_date + 30),
  (:t, 'asana', 'w3', 'default_task', true, now() - interval '2 days', current_date - 10),
  (:t, 'asana', 'w4', 'default_task', false, NULL, NULL),
  (:t, 'asana', 'w5', 'default_task', false, NULL, NULL);
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, p.id FROM core.work_item w JOIN core.project p
    ON p.tenant_id = w.tenant_id AND (w.source_id, p.source_id) IN
      (('w1', '1001'), ('w2', '1001'), ('w2', '1002'), ('w3', '1001'), ('w4', '1002'))
  WHERE w.tenant_id = :t;
INSERT INTO core.project (id, tenant_id, source, source_id, name)
  VALUES ('{OP}', :o, 'asana', '9001', 'Other Asana');
INSERT INTO core.work_item (tenant_id, source, source_id) VALUES (:o, 'asana', 'o1');
INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)
  SELECT w.tenant_id, w.id, '{OP}' FROM core.work_item w WHERE w.tenant_id = :o
"""  # noqa: S608


@pytest.fixture
def task_db(migrated_url: str) -> Iterator[str]:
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
async def client(task_db: str) -> AsyncIterator[httpx.AsyncClient]:
    async with http_client(task_db) as http:
        yield http


async def _result(client: httpx.AsyncClient, query: dict[str, Any]) -> Any:
    body = {"items": [{"widgetId": "w", "query": query}], "globalFilters": {}}
    return (await client.post("/api/query", json=body)).json()["results"][0]


async def _records(
    client: httpx.AsyncClient, query: dict[str, Any], selected: str | None = None
) -> list[dict[str, Any]]:
    body: dict[str, Any] = {"query": query, "globalFilters": {}}
    if selected is not None:
        body["selected"] = selected
    data = (await client.post("/api/query/drilldown", json=body)).json()
    names = [c["name"] for c in data["columns"]]
    return [dict(zip(names, row, strict=True)) for row in data["rows"]]


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_a_total_counts_a_task_of_two_projects_once(
    client: httpx.AsyncClient,
) -> None:
    assert (await _result(client, {"metric": "open_tasks"}))["rows"] == [[4]]
    assert (await _result(client, {"metric": "overdue_tasks"}))["rows"] == [[1]]
    assert (await _result(client, {"metric": "task_status"}))["rows"] == [[4, 1, 1]]


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
async def test_req019_tasks_per_project_show_the_open_overdue_and_completed_counts(
    client: httpx.AsyncClient,
) -> None:
    result = await _result(client, {"metric": "task_status", "dimensions": ["project"]})

    assert [c["name"] for c in result["columns"]] == [
        "project",
        "open_tasks",
        "overdue_tasks",
        "completed_tasks",
    ]
    # The task of both projects counts in each of them. A task without a project has its own row.
    assert result["rows"] == [
        ["Asana Alpha", 2, 1, 1],
        ["Asana Beta", 2, 0, 0],
        ["No project", 1, 0, 0],
    ]
    assert result["rowKeys"] == [P1, P2, None]
    open_only = await _result(client, {"metric": "open_tasks", "dimensions": ["project"]})
    assert open_only["rows"] == [["Asana Alpha", 2], ["Asana Beta", 2], ["No project", 1]]
    overdue = await _result(client, {"metric": "overdue_tasks", "dimensions": ["project"]})
    assert overdue["rows"] == [["Asana Alpha", 1]]


@pytest.mark.req("REQ-019")
async def test_req019_a_task_metric_takes_the_project_only_and_no_period(
    client: httpx.AsyncClient,
) -> None:
    for query in (
        {"metric": "open_tasks", "dimensions": ["person"]},
        {"metric": "open_tasks", "time_range": "2026-01"},
    ):
        body = {"items": [{"widgetId": "w", "query": query}], "globalFilters": {}}
        assert (await client.post("/api/query", json=body)).status_code == 422


@pytest.mark.req("REQ-028")
async def test_req028_the_records_of_a_project_are_its_tasks_without_a_name(
    client: httpx.AsyncClient,
) -> None:
    of_alpha = await _records(client, {"metric": "open_tasks", "dimensions": ["project"]}, P1)

    # An Asana task has no name in AIAD: a record shows its project, its kind and its dates.
    assert list(of_alpha[0]) == [
        "project_name",
        "kind",
        "due_date",
        "is_overdue",
        "completed",
        "completed_at",
        "created_at",
        "client_id",
    ]
    assert [(r["kind"], r["is_overdue"], r["client_id"]) for r in of_alpha] == [
        ("default_task", True, CLIENT),
        ("milestone", False, CLIENT),
    ]
    overdue = await _records(client, {"metric": "overdue_tasks"})
    assert [(r["project_name"], r["completed"]) for r in overdue] == [("Asana Alpha", False)]
    # Without a project, a task of two projects is one record for each project.
    every = await _records(client, {"metric": "task_status"})
    assert sorted(str(r["project_name"]) for r in every) == [
        "Asana Alpha",
        "Asana Alpha",
        "Asana Alpha",
        "Asana Beta",
        "Asana Beta",
        "None",
    ]


@pytest.mark.req("REQ-019")
def test_req019_a_task_due_today_in_berlin_is_not_overdue_and_one_due_yesterday_is(
    task_db: str,
) -> None:
    engine = create_engine(task_db)
    today = "(now() AT TIME ZONE 'Europe/Berlin')::date"
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.work_item (tenant_id, source, source_id, completed, due_date)"  # noqa: S608
                f" VALUES (:t, 'asana', 'due-today', false, {today}),"
                f" (:t, 'asana', 'due-yesterday', false, {today} - 1),"
                f" (:t, 'asana', 'done-yesterday', true, {today} - 1)"
            ),
            {"t": T},
        )
    # At each moment, the date of one of these session time zones is not the date in Berlin.
    # A view that used the date of the session would fail in that zone.
    found = []
    for zone in ("Pacific/Kiritimati", "Etc/GMT+12"):
        with engine.connect() as conn:
            conn.execute(text("SELECT set_config('TimeZone', :zone, true)"), {"zone": zone})
            _as_role(conn, "aiad_app", T, "management")
            rows = conn.execute(
                text(
                    f"SELECT due_date = {today} AS due_today, completed, is_overdue"  # noqa: S608
                    f" FROM curated.v_work_item WHERE due_date IN ({today}, {today} - 1)"
                )
            ).all()
        found.append(sorted(tuple(r) for r in rows))
    engine.dispose()
    # (due today, completed, overdue): only the open task of yesterday is overdue.
    expected = [(False, False, True), (False, True, False), (True, False, False)]
    assert found == [expected, expected]


@pytest.mark.req("REQ-098")
async def test_req098_a_work_item_of_another_source_is_not_an_asana_task(
    task_db: str, client: httpx.AsyncClient
) -> None:
    engine = create_engine(task_db)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.work_item (tenant_id, source, source_id, completed)"
                " VALUES (:t, 'other-tool', 'x1', false)"
            ),
            {"t": T},
        )
    engine.dispose()
    assert (await _result(client, {"metric": "open_tasks"}))["rows"] == [[4]]
    assert len(await _records(client, {"metric": "open_tasks"})) == 5


def _visible(engine: Engine, role: str, tenant: str, roles: str) -> int:
    with engine.connect() as conn:
        _as_role(conn, role, tenant, roles)
        return int(conn.execute(text("SELECT count(*) FROM curated.v_work_item")).scalar_one())


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-066")
def test_req066_the_view_shows_only_the_tenant_rows_and_only_to_management(task_db: str) -> None:
    engine = create_engine(task_db)
    assert _visible(engine, "aiad_app", T, "management") == 6
    assert _visible(engine, "aiad_ai", T, "management") == 6
    assert _visible(engine, "aiad_app", OTHER, "management") == 1
    assert _visible(engine, "aiad_app", T, "admin") == 0
    assert _visible(engine, "aiad_app", T, "") == 0
    with engine.connect() as conn:
        _as_role(conn, "aiad_ai", T, "management")
        with pytest.raises(DBAPIError, match="permission denied|not automatically updatable"):
            conn.execute(text("DELETE FROM curated.v_work_item"))
    engine.dispose()


@pytest.mark.req("REQ-077")
def test_req077_the_view_has_no_column_for_a_task_name_or_a_person(task_db: str) -> None:
    engine = create_engine(task_db)
    with engine.connect() as conn:
        columns = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'curated' AND table_name = 'v_work_item' ORDER BY 1"
            )
        ).scalars()
        assert list(columns) == [
            "client_id",
            "completed",
            "completed_at",
            "created_at",
            "due_date",
            "is_overdue",
            "kind",
            "project_id",
            "project_name",
            "tenant_id",
            "work_item_id",
        ]
    engine.dispose()
