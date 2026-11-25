"""Curated hours aggregates and views with fixed synthetic numbers (REQ-019, REQ-066).

January 2026 has 22 working days. Person A works 40 h/week (8 h/day) and is absent on
12-13 Jan: 20 days x 8 h = 160 h available. Person B works 20 h/week (4 h/day): 88 h available.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.metrics.refresh import handle_refresh, refresh_hours
from aiad.sync.queue import Job
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
A, B, TEAM, CLIENT, P1, P2 = (f"00000000-0000-0000-0000-{n:012d}" for n in range(1, 7))
P3 = "00000000-0000-0000-0000-000000000007"
AS_OF = date(2026, 2, 28)

_SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{CLIENT}', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{P1}', :t, 'moco', 'p1', '{CLIENT}', 'Synthetic P1'),
  ('{P2}', :t, 'moco', 'p2', '{CLIENT}', 'Synthetic P2');
INSERT INTO core.person (id, tenant_id, name) VALUES
  ('{A}', :t, 'Person A'), ('{B}', :t, 'Person B');
INSERT INTO core.team (id, tenant_id, name) VALUES ('{TEAM}', :t, 'Synthetic Team');
INSERT INTO core.team_member (tenant_id, team_id, person_id) VALUES
  (:t, '{TEAM}', '{A}'), (:t, '{TEAM}', '{B}');
INSERT INTO core.employment_contract
  (tenant_id, source, source_id, person_id, valid_from, valid_to, weekly_target_hours) VALUES
  (:t, 'moco', 'e1', '{A}', '2026-01-01', '2026-01-31', 40),
  (:t, 'moco', 'e2', '{B}', '2026-01-01', '2026-01-31', 20);
INSERT INTO core.absence (tenant_id, source, source_id, person_id, starts_on, ends_on)
  VALUES (:t, 'moco', 'a1', '{A}', '2026-01-12', '2026-01-13');
INSERT INTO core.budget (tenant_id, source, source_id, project_id, budget_hours) VALUES
  (:t, 'moco', 'b1', '{P1}', 100), (:t, 'moco', 'b2', '{P2}', 50);
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable) VALUES
  (:t, 'moco', 't1', '{A}', '{P1}', '2026-01-05', 8, true),
  (:t, 'moco', 't2', '{A}', '{P1}', '2026-01-06', 4, true),
  (:t, 'moco', 't3', '{A}', '{P2}', '2026-01-06', 2, false),
  (:t, 'moco', 't4', '{B}', '{P1}', '2026-01-05', 4, true),
  (:t, 'moco', 't5', '{B}', '{P2}', '2026-01-07', 2, false),
  (:t, 'moco', 't6', '{A}', '{P1}', '2026-02-02', 10, true);
"""
# Another tenant with one hour entry: its rows must stay out of the refreshed tenant.
_SEED_OTHER = """
INSERT INTO core.person (id, tenant_id, name) 
  VALUES ('00000000-0000-0000-0000-000000000011', :o, 'Other Person');
INSERT INTO core.project (id, tenant_id, source, source_id, name)
  VALUES ('00000000-0000-0000-0000-000000000012', :o, 'moco', 'p1', 'Other Project');
INSERT INTO core.time_entry
  (tenant_id, source, source_id, person_id, project_id, entry_date, hours, billable)
  VALUES (:o, 'moco', 't1', '00000000-0000-0000-0000-000000000011',
    '00000000-0000-0000-0000-000000000012', '2026-01-05', 5, true);
"""
_IDS = {"A": A, "B": B, "TEAM": TEAM, "CLIENT": CLIENT, "P1": P1, "P2": P2}
_CLEAN = (
    "curated.agg_hours_daily",
    "curated.agg_capacity_daily",
    "core.time_entry",
    "core.budget",
    "core.absence",
    "core.employment_contract",
    "core.team_member",
    "core.team",
    "core.person",
    "core.project",
    "core.client",
)


def _fill(sql: str) -> list[str]:
    return [s for s in sql.format(**_IDS).split(";") if s.strip()]


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine with the seeded data committed; removed afterwards."""
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    clean()
    with engine.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": T})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": OTHER})
    yield engine
    clean()
    engine.dispose()


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=2)
    yield engine
    await engine.dispose()


async def _refresh(worker: AsyncEngine, tenant: str = T) -> None:
    await run_job(worker, tenant, lambda s: refresh_hours(s, AS_OF))


def _view(conn: Connection, view: str, dimension: str, month: str) -> dict[str, dict[str, Decimal]]:
    _as_role(conn, "aiad_app", T, "management")
    rows = conn.execute(
        text(
            f"SELECT dimension_id::text AS id, * FROM curated.{view}"  # noqa: S608
            " WHERE tenant_id = :t AND dimension = :d AND period_month = :m"
        ),
        {"t": T, "d": dimension, "m": month},
    ).mappings()
    return {r["id"]: dict(r) for r in rows}


def _as_role(conn: Connection, role: str, tenant: str, roles: str) -> None:
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"),
        {"t": tenant, "r": roles},
    )
    conn.execute(text(f"SET LOCAL ROLE {role}"))


@pytest.mark.req("REQ-019")
async def test_req019_utilization_matches_hand_calculation_per_person_and_team(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        people = _view(conn, "v_utilization", "person", "2026-01-01")
        team = _view(conn, "v_utilization", "team", "2026-01-01")
        february = _view(conn, "v_utilization", "person", "2026-02-01")
    assert (people[A]["booked_hours"], people[A]["available_hours"]) == (Decimal(14), Decimal(160))
    assert people[A]["utilization"] == Decimal("0.0875")
    assert (people[B]["booked_hours"], people[B]["available_hours"]) == (Decimal(6), Decimal(88))
    assert people[B]["utilization"] == Decimal("0.0682")
    assert (team[TEAM]["booked_hours"], team[TEAM]["available_hours"]) == (
        Decimal(20),
        Decimal(248),
    )
    assert team[TEAM]["utilization"] == Decimal("0.0806")
    # The contract ended in January: no available hours, so no ratio instead of a division error.
    assert february[A]["available_hours"] == 0
    assert february[A]["utilization"] is None


@pytest.mark.req("REQ-019")
async def test_req019_billable_ratio_matches_hand_calculation_per_dimension(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        ratio = {
            d: _view(conn, "v_billable_ratio", d, "2026-01-01")
            for d in ("person", "team", "client", "project")
        }
    assert ratio["person"][A]["billable_ratio"] == Decimal("0.8571")  # 12 / 14
    assert ratio["person"][B]["billable_ratio"] == Decimal("0.6667")  # 4 / 6
    assert ratio["team"][TEAM]["billable_ratio"] == Decimal("0.8000")  # 16 / 20
    assert ratio["client"][CLIENT]["billable_ratio"] == Decimal("0.8000")
    assert ratio["project"][P1]["billable_ratio"] == Decimal("1.0000")  # 16 / 16
    assert ratio["project"][P2]["billable_ratio"] == Decimal("0.0000")  # 0 / 4


@pytest.mark.req("REQ-019")
async def test_req019_budget_burn_is_cumulative_booked_over_budget_hours(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        project = {
            m: _view(conn, "v_budget_burn", "project", m) for m in ("2026-01-01", "2026-02-01")
        }
        client = {
            m: _view(conn, "v_budget_burn", "client", m) for m in ("2026-01-01", "2026-02-01")
        }
    assert project["2026-01-01"][P1]["budget_burn"] == Decimal("0.1600")  # 16 / 100
    assert project["2026-02-01"][P1]["budget_burn"] == Decimal("0.2600")  # 26 / 100
    assert project["2026-02-01"][P1]["booked_hours"] == 10
    assert project["2026-01-01"][P2]["budget_burn"] == Decimal("0.0800")  # 4 / 50
    assert client["2026-01-01"][CLIENT]["budget_burn"] == Decimal("0.1333")  # 20 / 150
    assert client["2026-02-01"][CLIENT]["budget_burn"] == Decimal("0.2000")  # 30 / 150


@pytest.mark.req("REQ-019")
async def test_req019_client_burn_uses_budgeted_projects_but_booked_hours_counts_all(
    owner: Engine, worker: AsyncEngine
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name)"
                " VALUES (:p, :t, 'moco', 'p3', :c, 'No Budget')"
            ),
            {"p": P3, "t": T, "c": CLIENT},
        )
        conn.execute(
            text(
                "INSERT INTO core.time_entry (tenant_id, source, source_id, person_id,"
                " project_id, entry_date, hours, billable)"
                " VALUES (:t, 'moco', 't7', :a, :p, '2026-01-08', 6, true)"
            ),
            {"t": T, "a": A, "p": P3},
        )
    await _refresh(worker)

    with owner.connect() as conn:
        client = _view(conn, "v_budget_burn", "client", "2026-01-01")
        project = _view(conn, "v_budget_burn", "project", "2026-01-01")
    assert client[CLIENT]["booked_hours"] == 26  # includes the 6 h unbudgeted project
    assert client[CLIENT]["cumulative_booked_hours"] == 20  # budgeted projects only
    assert client[CLIENT]["budget_burn"] == Decimal("0.1333")  # 20 / 150, not 26 / 150
    assert project[P3]["budget_burn"] is None


@pytest.mark.req("REQ-019")
async def test_req019_concurrent_refreshes_of_one_tenant_give_the_same_rows(
    owner: Engine, worker: AsyncEngine
) -> None:
    await asyncio.gather(*(_refresh(worker) for _ in range(2)))

    with owner.connect() as conn:
        counts = [
            conn.execute(
                text(f"SELECT count(*) FROM curated.{t} WHERE tenant_id = :t"),  # noqa: S608
                {"t": T},
            ).scalar_one()
            for t in ("agg_hours_daily", "agg_capacity_daily")
        ]
    assert counts == [6, 42]


@pytest.mark.req("REQ-019")
async def test_req019_refresh_is_idempotent_and_stays_in_the_job_tenant(
    owner: Engine, worker: AsyncEngine
) -> None:
    job = Job(uuid.uuid4(), T, "high", "aggregate.refresh", {}, 1, 3, "worker-1")
    await _refresh(worker)
    await run_job(worker, T, lambda s: handle_refresh(s, job))

    count = "SELECT count(*) FROM curated.{} WHERE tenant_id = :t"
    with owner.connect() as conn:
        counts = [
            conn.execute(text(count.format(table)), {"t": T}).scalar_one()
            for table in ("agg_hours_daily", "agg_capacity_daily")
        ]
        other = conn.execute(text(count.format("agg_hours_daily")), {"t": OTHER}).scalar_one()
    assert counts == [6, 42]  # 6 person-project days; 22 + 20 capacity days
    assert other == 0


@pytest.mark.req("REQ-066")
async def test_req066_views_return_only_the_tenant_rows_and_only_to_management(
    owner: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)
    await _refresh(worker, OTHER)
    sql = text("SELECT count(*) FROM curated.v_billable_ratio")

    def visible(role: str, tenant: str, roles: str) -> int:
        with owner.connect() as conn:
            _as_role(conn, role, tenant, roles)
            return int(conn.execute(sql).scalar_one())

    assert visible("aiad_app", T, "management") == 10  # January 2+1+1+2 rows, February 1+1+1+1
    assert visible("aiad_ai", T, "management") == 10
    assert visible("aiad_app", T, "") == 0
    assert visible("aiad_app", T, "admin") == 0
    assert (
        visible("aiad_app", OTHER, "management") == 2
    )  # person and project; no team and no client


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize("table", ["agg_hours_daily", "agg_capacity_daily"])
async def test_req066_app_and_ai_read_no_row_directly_from_the_aggregate_tables(
    owner: Engine, worker: AsyncEngine, role: str, table: str
) -> None:
    await _refresh(worker)

    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        rows = conn.execute(text(f"SELECT count(*) FROM curated.{table}")).scalar_one()  # noqa: S608
    assert rows == 0


@pytest.mark.req("REQ-019")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO curated.agg_hours_daily"
        " VALUES ('futurebrains', '2026-01-05', '{A}', '{P1}', 1, 1)",
        "UPDATE curated.agg_hours_daily SET booked_hours = 0",
        "DELETE FROM curated.agg_hours_daily",
        "UPDATE curated.agg_capacity_daily SET available_hours = 0",
        "DELETE FROM curated.v_utilization",
        "UPDATE curated.v_billable_ratio SET booked_hours = 0",
        "INSERT INTO curated.v_budget_burn (tenant_id) VALUES ('futurebrains')",
    ],
)
def test_req019_app_and_ai_roles_cannot_write_in_curated(
    owner: Engine, role: str, statement: str
) -> None:
    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        with pytest.raises(DBAPIError, match="permission denied|not automatically updatable"):
            conn.execute(text(statement.format(**_IDS)))
