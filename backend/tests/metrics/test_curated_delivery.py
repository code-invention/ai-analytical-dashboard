"""Curated issue aggregate, v_delivery_health and v_pipeline with fixed synthetic numbers.

At 2026-02-20, project P1 has three open issues: story i2 and bug i3 sit in sprint S1, which
ended on 2026-02-10 (overdue), and bug i4 has no sprint. Issue i1 of S1 is resolved.
"""

from collections.abc import AsyncIterator, Iterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.metrics.refresh import refresh_issues
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
CLIENT, P1, P2, S0, S1, A, B, CO = (f"00000000-0000-0000-0000-{n:012d}" for n in range(1, 9))
AS_OF = date(2026, 2, 20)

_SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('{CLIENT}', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name) VALUES
  ('{P1}', :t, 'jira', 'p1', '{CLIENT}', 'Synthetic P1'),
  ('{P2}', :t, 'jira', 'p2', '{CLIENT}', 'Synthetic P2');
INSERT INTO core.person (id, tenant_id, name) VALUES ('{A}', :t, 'Owner A'), ('{B}', :t, 'Owner B');
INSERT INTO core.sprint (id, tenant_id, source, source_id, project_id, name, start_date, end_date)
  VALUES
  ('{S0}', :t, 'jira', 's0', '{P1}', 'Sprint 0', '2026-01-06', '2026-01-20'),
  ('{S1}', :t, 'jira', 's1', '{P1}', 'Sprint 1', '2026-01-27', '2026-02-10');
INSERT INTO core.issue (tenant_id, source, source_id, project_id, sprint_id, issue_key,
  issue_type, status, created_at, resolved_at) VALUES
  (:t, 'jira', 'i1', '{P1}', '{S1}', 'P1-1', 'Story', 'Done', '2026-01-27', '2026-02-05'),
  (:t, 'jira', 'i2', '{P1}', '{S1}', 'P1-2', 'Story', 'Open', '2026-01-27', NULL),
  (:t, 'jira', 'i3', '{P1}', '{S1}', 'P1-3', 'Bug', 'Open', '2026-01-28', NULL),
  (:t, 'jira', 'i4', '{P1}', NULL, 'P1-4', 'bug', 'Open', '2026-02-10', NULL),
  (:t, 'jira', 'i5', '{P1}', '{S0}', 'P1-5', 'Story', 'Done', '2026-01-10', '2026-01-25'),
  (:t, 'jira', 'i6', '{P2}', NULL, 'P2-1', 'Bug', 'Done', '2026-02-01', '2026-02-02');
INSERT INTO core.company (id, tenant_id, source, source_id, name, client_id)
  VALUES ('{CO}', :t, 'hubspot', 'co1', 'Synthetic Company', '{CLIENT}');
INSERT INTO core.deal (tenant_id, source, source_id, company_id, owner_id, name, pipeline,
  stage, status, amount) VALUES
  (:t, 'hubspot', 'd1', '{CO}', '{A}', 'Deal 1', 'sales', 'qualified', 'open', 1000),
  (:t, 'hubspot', 'd2', '{CO}', '{A}', 'Deal 2', 'sales', 'qualified', 'open', 500),
  (:t, 'hubspot', 'd3', '{CO}', '{B}', 'Deal 3', 'sales', 'won', 'won', 2000),
  (:t, 'hubspot', 'd4', NULL, '{A}', 'Deal 4', 'sales', 'qualified', 'open', 300);
"""
_SEED_OTHER = """
INSERT INTO core.project (id, tenant_id, source, source_id, name)
  VALUES ('00000000-0000-0000-0000-000000000012', :o, 'jira', 'p1', 'Other Project');
INSERT INTO core.issue (tenant_id, source, source_id, project_id, issue_key, issue_type, status,
  created_at) VALUES (:o, 'jira', 'i1', '00000000-0000-0000-0000-000000000012', 'O-1', 'Bug',
  'Open', '2026-02-01');
"""
_IDS = {
    "CLIENT": CLIENT, "P1": P1, "P2": P2, "S0": S0, "S1": S1, "A": A, "B": B, "CO": CO,
}  # fmt: skip
_CLEAN = (
    "curated.agg_issue_daily",
    "core.deal",
    "core.company",
    "core.issue",
    "core.sprint",
    "core.person",
    "core.project",
    "core.client",
)


def _fill(sql: str) -> list[str]:
    return [s for s in sql.format(**_IDS).split(";") if s.strip()]


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine; the seed is committed by `seeded` tests and removed afterwards."""
    engine = create_engine(migrated_url)

    def clean() -> None:
        with engine.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    clean()
    yield engine
    clean()
    engine.dispose()


@pytest.fixture
def seeded(owner: Engine) -> Engine:
    with owner.begin() as conn:
        for statement in _fill(_SEED):
            conn.execute(text(statement), {"t": T})
        for statement in _fill(_SEED_OTHER):
            conn.execute(text(statement), {"o": OTHER})
    return owner


@pytest.fixture
async def worker(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker"), pool_size=2)
    yield engine
    await engine.dispose()


async def _refresh(worker: AsyncEngine, tenant: str = T) -> None:
    await run_job(worker, tenant, lambda s: refresh_issues(s, AS_OF))


def _as_role(conn: Connection, role: str, tenant: str, roles: str) -> None:
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"),
        {"t": tenant, "r": roles},
    )
    conn.execute(text(f"SET LOCAL ROLE {role}"))


def _rows(conn: Connection, sql: str) -> list[dict[str, object]]:
    _as_role(conn, "aiad_app", T, "management")
    return [dict(r) for r in conn.execute(text(sql)).mappings()]


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-031")
async def test_req019_delivery_health_matches_hand_calculation(
    seeded: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with seeded.connect() as conn:
        rows = {
            str(r["project_id"]): r for r in _rows(conn, "SELECT * FROM curated.v_delivery_health")
        }
    p1, p2 = rows[P1], rows[P2]
    assert p1["as_of_day"] == AS_OF
    assert (p1["open_issues"], p1["overdue_issues"]) == (3, 2)
    assert p1["overdue_share"] == Decimal("0.6667")  # 2 of 3 open issues sit in an ended sprint
    assert str(p1["sprint_id"]) == S1
    assert (p1["sprint_issues"], p1["sprint_resolved"]) == (3, 1)
    assert p1["sprint_completion"] == Decimal("0.3333")  # 1 of 3 issues of the latest sprint
    assert p1["open_bugs"] == 2  # i3 and i4 (issue type compared without case)
    assert p1["oldest_open_bug_age_days"] == 23  # i3: 2026-01-28 to 2026-02-20
    assert p1["avg_open_bug_age_days"] == Decimal("16.5")  # (23 + 10) / 2
    # All issues resolved and no sprint: no ratio instead of a division error.
    assert (p2["open_issues"], p2["open_bugs"]) == (0, 0)
    assert p2["overdue_share"] is None
    assert p2["oldest_open_bug_age_days"] is None
    assert p2["sprint_completion"] is None


@pytest.mark.req("REQ-019")
async def test_req019_issue_aggregate_keeps_the_state_of_each_day(
    seeded: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)

    with seeded.connect() as conn:
        by_day = {
            r["day"]: r
            for r in conn.execute(
                text(
                    "SELECT * FROM curated.agg_issue_daily WHERE tenant_id = :t AND project_id = :p"
                ),
                {"t": T, "p": P1},
            ).mappings()
        }
    assert min(by_day) == date(2026, 1, 10)  # first issue of the project
    assert by_day[date(2026, 1, 10)]["open_issues"] == 1
    # 2026-02-04: i1 is still open, sprint S1 has not ended, so nothing is overdue.
    assert (
        by_day[date(2026, 2, 4)]["open_issues"],
        by_day[date(2026, 2, 4)]["overdue_issues"],
    ) == (
        3,
        0,
    )
    assert (
        by_day[date(2026, 2, 11)]["overdue_issues"] == 2
    )  # S1 ended; i1 resolved on 02-05; i4 has no sprint
    assert len(by_day) == 42  # every day from 2026-01-10 to 2026-02-20


@pytest.mark.req("REQ-019")
async def test_req019_issue_refresh_is_idempotent_and_stays_in_the_job_tenant(
    seeded: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)
    await _refresh(worker)

    sql = text("SELECT count(*) FROM curated.agg_issue_daily WHERE tenant_id = :t")
    with seeded.connect() as conn:
        counts = [conn.execute(sql, {"t": t}).scalar_one() for t in (T, OTHER)]
    assert counts == [42 + 20, 0]  # P1 from 01-10, P2 from 02-01; the other tenant is untouched


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-029")
async def test_req019_pipeline_groups_deals_per_stage_client_and_owner(seeded: Engine) -> None:
    with seeded.connect() as conn:
        rows = _rows(conn, "SELECT * FROM curated.v_pipeline")
    got = {(r["stage"], str(r["owner_id"]), r["company_id"] is not None): r for r in rows}
    assert len(rows) == 3
    qualified = got[("qualified", A, True)]
    assert (qualified["deal_count"], qualified["total_amount"]) == (2, Decimal("1500.00"))
    assert str(qualified["client_id"]) == CLIENT
    assert got[("won", B, True)]["total_amount"] == Decimal("2000.00")
    assert got[("qualified", A, False)]["client_id"] is None  # deal without a company


@pytest.mark.req("REQ-019")
async def test_req019_deal_view_has_one_row_per_deal_with_stage_owner_and_company_names(
    seeded: Engine,
) -> None:
    with seeded.begin() as conn:
        conn.execute(
            text(
                "UPDATE core.deal SET stage_label = 'Qualified to buy', stage_position = 3"
                " WHERE tenant_id = :t AND source_id = 'd1'"
            ),
            {"t": T},
        )
        conn.execute(
            text("UPDATE core.deal SET stage = NULL WHERE tenant_id = :t AND source_id = 'd4'"),
            {"t": T},
        )
    with seeded.connect() as conn:
        rows = {r["deal_name"]: r for r in _rows(conn, "SELECT * FROM curated.v_deal")}
    assert len(rows) == 4
    first, second, won, bare = (rows[f"Deal {n}"] for n in (1, 2, 3, 4))
    # The stage name is the HubSpot name, or the stage ID when no name is stored.
    assert (first["stage_name"], first["stage_position"]) == ("Qualified to buy", 3)
    assert (second["stage_name"], second["stage_position"]) == ("qualified", None)
    # One key per stage of a pipeline, and none for a deal without a stage.
    assert first["stage_id"] == second["stage_id"] != won["stage_id"]
    assert (bare["stage_id"], bare["stage_name"], bare["company_name"]) == (None, None, None)
    assert (first["person_name"], first["owner_name"], str(first["person_id"])) == (
        "Owner A",
        "Owner A",
        A,
    )
    assert (won["status"], won["amount"], won["person_name"]) == (
        "won",
        Decimal("2000.00"),
        "Owner B",
    )
    assert (first["company_name"], str(first["client_id"])) == ("Synthetic Company", CLIENT)


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-029")
def test_req019_pipeline_returns_no_rows_without_hubspot_data(owner: Engine) -> None:
    with owner.connect() as conn:
        assert _rows(conn, "SELECT * FROM curated.v_pipeline") == []
        assert _rows(conn, "SELECT * FROM curated.v_deal") == []
        assert _rows(conn, "SELECT * FROM curated.v_delivery_health") == []


@pytest.mark.req("REQ-066")
async def test_req066_views_return_only_the_tenant_rows_and_only_to_management(
    seeded: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)
    await _refresh(worker, OTHER)

    def visible(view: str, role: str, tenant: str, roles: str) -> int:
        with seeded.connect() as conn:
            _as_role(conn, role, tenant, roles)
            return int(conn.execute(text(f"SELECT count(*) FROM curated.{view}")).scalar_one())  # noqa: S608

    assert visible("v_delivery_health", "aiad_app", T, "management") == 2
    assert visible("v_delivery_health", "aiad_ai", T, "management") == 2
    assert visible("v_delivery_health", "aiad_app", OTHER, "management") == 1
    assert visible("v_pipeline", "aiad_app", T, "management") == 3
    assert visible("v_pipeline", "aiad_app", OTHER, "management") == 0
    assert visible("v_deal", "aiad_app", T, "management") == 4
    assert visible("v_deal", "aiad_ai", T, "management") == 4
    assert visible("v_deal", "aiad_app", OTHER, "management") == 0
    for view in ("v_delivery_health", "v_pipeline", "v_deal"):
        assert visible(view, "aiad_app", T, "") == 0
        assert visible(view, "aiad_app", T, "admin") == 0
    # The aggregate gives app and AI no row directly; they read the views.
    assert visible("agg_issue_daily", "aiad_app", T, "management") == 0


@pytest.mark.req("REQ-019")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO curated.agg_issue_daily"
        " VALUES ('futurebrains', '2026-01-05', '{P1}', 1, 0, 0, 0, NULL)",
        "UPDATE curated.agg_issue_daily SET open_issues = 0",
        "DELETE FROM curated.agg_issue_daily",
        "DELETE FROM curated.v_pipeline",
        "DELETE FROM curated.v_deal",
        "UPDATE curated.v_delivery_health SET open_bugs = 0",
    ],
)
def test_req019_app_and_ai_roles_cannot_write_in_curated(
    owner: Engine, role: str, statement: str
) -> None:
    with owner.connect() as conn:
        _as_role(conn, role, T, "management")
        with pytest.raises(DBAPIError, match="permission denied|not automatically updatable"):
            conn.execute(text(statement.format(**_IDS)))


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-031")
async def test_req019_sprint_completion_ignores_a_sprint_that_has_not_started(
    seeded: Engine, worker: AsyncEngine
) -> None:
    with seeded.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.sprint (tenant_id, source, source_id, project_id, name,"
                " state, start_date, end_date) VALUES (:t, 'jira', 's2', :p, 'Future', 'future',"
                " '2026-03-01', '2026-03-14')"
            ),
            {"t": T, "p": P1},
        )
    await _refresh(worker)

    with seeded.connect() as conn:
        rows = _rows(conn, f"SELECT * FROM curated.v_delivery_health WHERE project_id = '{P1}'")  # noqa: S608
    assert str(rows[0]["sprint_id"]) == S1  # the future sprint ends later but has not started
    assert rows[0]["sprint_completion"] == Decimal("0.3333")


@pytest.mark.req("REQ-019")
async def test_req019_issue_days_follow_berlin_time_not_utc(
    seeded: Engine, worker: AsyncEngine
) -> None:
    p3 = "00000000-0000-0000-0000-000000000031"
    with seeded.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO core.project (id, tenant_id, source, source_id, name)"
                " VALUES (:p, :t, 'jira', 'p3', 'Synthetic P3')"
            ),
            {"t": T, "p": p3},
        )
        # 00:30 Berlin on 02-10 is 23:30 UTC on 02-09; resolved 00:30 Berlin on 02-13.
        conn.execute(
            text(
                "INSERT INTO core.issue (tenant_id, source, source_id, project_id, issue_key,"
                " issue_type, status, created_at, resolved_at) VALUES (:t, 'jira', 'i9', :p,"
                " 'P3-1', 'Bug', 'Done', '2026-02-09T23:30:00Z', '2026-02-12T23:30:00Z')"
            ),
            {"t": T, "p": p3},
        )
    await _refresh(worker)

    with seeded.connect() as conn:
        by_day = {
            r["day"]: r
            for r in conn.execute(
                text("SELECT * FROM curated.agg_issue_daily WHERE project_id = :p"), {"p": p3}
            ).mappings()
        }
    assert min(by_day) == date(2026, 2, 10)
    assert by_day[date(2026, 2, 12)]["open_bugs"] == 1
    assert by_day[date(2026, 2, 12)]["oldest_open_bug_age_days"] == 2
    assert by_day[date(2026, 2, 13)]["open_bugs"] == 0
