"""Inactive employee, team lead and client roles (AIAD-151, REQ-054, REQ-066).

The policies exist and are proven, but no production path reaches them: the group map CHECK
and TenantContext refuse the role names. The fixtures here set the scope directly in the DB.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from aiad.auth.roles import INACTIVE_ROLES
from aiad.tenancy.context import MissingTenantContextError, TenantContext, tenant_session
from isolation.support import tenants

TENANT = "code-invention"
VIEWS = (
    "curated.v_utilization",
    "curated.v_billable_ratio",
    "curated.v_hours_daily",
    "curated.v_budget_burn",
)
BY_DIMENSION = "SELECT dimension_id FROM {view} WHERE dimension = '{dimension}'"
TOTAL_HOURS = "SELECT sum(booked_hours) FROM curated.v_billable_ratio WHERE dimension = 'person'"
integration = pytest.mark.integration
Rows = list[tuple[Any, ...]]


@dataclass(frozen=True)
class Scope:
    roles: str
    person: str = ""
    teams: str = ""
    clients: str = ""


def set_scope(conn: Connection, tenant: str, scope: Scope) -> None:
    conn.execute(
        text(
            "SELECT set_config('app.tenant_id', :t, true), set_config('app.user_id', 'fx', true),"
            " set_config('app.roles', :r, true), set_config('app.person_id', :p, true),"
            " set_config('app.team_ids', :tm, true), set_config('app.client_ids', :c, true)"
        ),
        {"t": tenant, "r": scope.roles, "p": scope.person, "tm": scope.teams, "c": scope.clients},
    )


def read(
    engine: Engine, scope: Scope, sql: str, tenant: str = TENANT, *, owner: bool = False
) -> Rows:
    """Run one query with the scope set; `owner` reads the tables as the view owner."""
    with engine.begin() as conn:
        set_scope(conn, tenant, scope)
        if owner:
            conn.execute(text("SET LOCAL ROLE aiad_curated_owner"))
        return [tuple(r) for r in conn.execute(text(sql))]


def col(rows: Rows) -> set[str]:
    return {str(r[0]) for r in rows}


def dimension(engine: Engine, scope: Scope, view: str, name: str) -> set[str]:
    return col(read(engine, scope, BY_DIMENSION.format(view=view, dimension=name)))


@dataclass(frozen=True)
class Fixture:
    person: str
    team: str
    team_people: set[str]
    client: str
    client_projects: set[str]
    client_people: set[str]


@pytest.fixture(scope="module")
def fx(seeded: list[str], owner_engine: Engine) -> Iterator[Fixture]:
    """Derive aggregate rows from the synthetic time entries; pick one person, team, client."""
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO curated.agg_hours_daily"
                " SELECT tenant_id, entry_date, person_id, project_id, sum(hours),"
                " coalesce(sum(hours) FILTER (WHERE billable), 0) FROM core.time_entry"
                " GROUP BY tenant_id, entry_date, person_id, project_id"
            )
        )
        conn.execute(
            text(
                "INSERT INTO curated.agg_capacity_daily"
                " SELECT DISTINCT tenant_id, entry_date, person_id, 8 FROM core.time_entry"
            )
        )
    with owner_engine.connect() as conn:

        def ids(sql: str, **params: str) -> set[str]:
            return {str(r[0]) for r in conn.execute(text(sql), {"t": TENANT, **params})}

        person = sorted(ids("SELECT person_id FROM curated.agg_hours_daily WHERE tenant_id = :t"))[
            0
        ]
        (team,) = ids(
            "SELECT team_id FROM core.team_member WHERE tenant_id = :t AND person_id = :p", p=person
        )
        people = ids(
            "SELECT person_id FROM core.team_member WHERE tenant_id = :t AND team_id = :g", g=team
        )
        worked = ids("SELECT project_id FROM curated.agg_hours_daily WHERE tenant_id = :t")
        clients = ids(
            "SELECT client_id FROM core.project WHERE tenant_id = :t AND client_id IS NOT NULL"
        )
        client = sorted(clients)[0]
        mine = ids("SELECT id FROM core.project WHERE tenant_id = :t AND client_id = :c", c=client)
        booked = ids(
            "SELECT h.person_id FROM curated.agg_hours_daily h JOIN core.project p"
            " ON p.id = h.project_id WHERE h.tenant_id = :t AND p.client_id = :c",
            c=client,
        )
    assert 1 < len(people) < 8
    assert len(clients) > 1
    yield Fixture(person, team, people, client, mine & worked, booked)
    with owner_engine.begin() as conn:
        conn.execute(text("DELETE FROM curated.agg_hours_daily"))
        conn.execute(text("DELETE FROM curated.agg_capacity_daily"))


@integration
@pytest.mark.req("REQ-054")
def test_req054_employee_sees_only_own_rows_in_every_view(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    scope = Scope("employee", person=fx.person)
    assert dimension(app, scope, "curated.v_billable_ratio", "person") == {fx.person}
    assert dimension(app, scope, "curated.v_hours_daily", "person") == {fx.person}
    assert dimension(app, scope, "curated.v_hours_daily", "team") == {fx.team}
    assert dimension(app, scope, "curated.v_utilization", "person") == {fx.person}
    # The team row is the employee's own team, built from the employee's hours only.
    assert dimension(app, scope, "curated.v_utilization", "team") == {fx.team}
    assert dimension(app, scope, "curated.v_billable_ratio", "project")
    assert dimension(app, scope, "curated.v_budget_burn", "client") == set()


@integration
@pytest.mark.req("REQ-054")
def test_req054_team_lead_sees_only_team_members(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    scope = Scope("team_lead", teams=fx.team)
    people = dimension(app, scope, "curated.v_utilization", "person")
    assert people
    assert people <= fx.team_people
    assert dimension(app, scope, "curated.v_utilization", "team") == {fx.team}
    assert dimension(app, scope, "curated.v_billable_ratio", "team") == {fx.team}
    assert dimension(app, scope, "curated.v_billable_ratio", "person") <= fx.team_people
    assert dimension(app, scope, "curated.v_hours_daily", "team") == {fx.team}
    assert dimension(app, scope, "curated.v_hours_daily", "person") <= fx.team_people
    # No policy gives a team lead the budget table, so the burn view is empty.
    assert read(app, scope, "SELECT 1 FROM curated.v_budget_burn") == []


@integration
@pytest.mark.req("REQ-054")
def test_req054_client_sees_only_its_projects(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    scope = Scope("client", clients=fx.client)
    projects = dimension(app, scope, "curated.v_billable_ratio", "project")
    assert projects
    assert projects <= fx.client_projects
    for view in ("curated.v_billable_ratio", "curated.v_hours_daily", "curated.v_budget_burn"):
        assert dimension(app, scope, view, "client") <= {fx.client}
    assert dimension(app, scope, "curated.v_hours_daily", "project") <= fx.client_projects
    assert dimension(app, scope, "curated.v_hours_daily", "person") <= fx.client_people
    # A client reads no team membership: the hours of its projects show without a team.
    assert dimension(app, scope, "curated.v_hours_daily", "team") <= {"None"}
    # Person rows only for people who booked on the client's projects; no team rows.
    assert dimension(app, scope, "curated.v_utilization", "person") <= fx.client_people
    assert dimension(app, scope, "curated.v_utilization", "team") == set()


@integration
@pytest.mark.req("REQ-054")
def test_req054_scoped_roles_read_only_their_rows_in_the_tables(
    owner_engine: Engine, fx: Fixture
) -> None:
    def table(scope: Scope, sql: str) -> set[str]:
        return col(read(owner_engine, scope, sql, owner=True))

    employee = Scope("employee", person=fx.person)
    assert table(employee, "SELECT person_id FROM curated.agg_hours_daily") == {fx.person}
    assert table(employee, "SELECT person_id FROM core.team_member") == {fx.person}
    lead = Scope("team_lead", teams=fx.team)
    assert table(lead, "SELECT team_id FROM core.team_member") == {fx.team}
    assert table(lead, "SELECT person_id FROM curated.agg_capacity_daily") <= fx.team_people
    client = Scope("client", clients=fx.client)
    assert table(client, "SELECT client_id FROM core.project") == {fx.client}
    assert table(client, "SELECT client_id FROM core.invoice") <= {fx.client}
    assert table(client, "SELECT id FROM core.client") == {fx.client}
    assert table(client, "SELECT project_id FROM core.budget") <= fx.client_projects
    assert table(client, "SELECT project_id FROM core.planned_billing") <= fx.client_projects
    for sql in ("SELECT 1 FROM core.time_entry", "SELECT 1 FROM core.internal_cost_rate"):
        for scope in (employee, lead, client):
            assert table(scope, sql) == set()


@integration
@pytest.mark.req("REQ-054")
def test_req054_a_scope_setting_without_the_role_name_gives_no_row(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    settings_only = Scope("admin", fx.person, fx.team, fx.client)
    for view in VIEWS:
        assert read(app, settings_only, f"SELECT 1 FROM {view}") == []  # noqa: S608
    assert read(app, Scope("employee"), "SELECT 1 FROM curated.v_utilization") == []


@integration
@pytest.mark.req("REQ-054")
def test_req054_scoped_roles_see_no_row_of_another_tenant(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    scope = Scope("employee,team_lead,client", fx.person, fx.team, fx.client)
    assert read(app, scope, "SELECT 1 FROM curated.v_utilization", tenant="ew-tec") == []


@integration
@pytest.mark.req("REQ-054")
def test_req054_management_and_admin_counts_are_unchanged(
    engine_for: Callable[[str], Engine], owner_engine: Engine, fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    with owner_engine.connect() as conn:
        names = tenants(conn)
        totals = {
            n: conn.execute(
                text("SELECT sum(booked_hours) FROM curated.agg_hours_daily WHERE tenant_id = :t"),
                {"t": n},
            ).scalar_one()
            for n in names
        }
    for name, total in totals.items():
        assert total > 0
        assert read(app, Scope("management,admin"), TOTAL_HOURS, name)[0][0] == total
        # Scope settings next to the Management role add and remove nothing.
        extra = Scope("management", fx.person, fx.team, fx.client)
        assert read(app, extra, TOTAL_HOURS, name)[0][0] == total
        assert read(app, Scope("admin"), "SELECT 1 FROM curated.v_utilization", name) == []


@integration
@pytest.mark.req("REQ-054")
def test_req054_new_policies_are_select_only_for_the_view_owner(owner_engine: Engine) -> None:
    sql = text(
        "SELECT cmd, roles::text, qual FROM pg_policies"
        " WHERE policyname IN ('employee_read', 'team_lead_read', 'client_read')"
    )
    with owner_engine.connect() as conn:
        rows = conn.execute(sql).all()
    assert len(rows) == 12
    for cmd, roles, qual in rows:
        assert (cmd, roles) == ("SELECT", "{aiad_curated_owner}")
        assert "app.tenant_id" in qual


@integration
@pytest.mark.req("REQ-054")
@pytest.mark.parametrize("role", sorted(INACTIVE_ROLES))
def test_req054_group_map_rejects_an_inactive_role(owner_engine: Engine, role: str) -> None:
    with pytest.raises(IntegrityError, match="tenant_group_map"), owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.tenant_group_map (tenant_id, group_object_id, role)"
                " VALUES ('eval', 'synthetic-group', :r)"
            ),
            {"r": role},
        )


@pytest.mark.req("REQ-054")
@pytest.mark.parametrize("role", sorted(INACTIVE_ROLES))
def test_req054_tenant_context_rejects_an_inactive_role(role: str) -> None:
    with pytest.raises(MissingTenantContextError, match="inactive"):
        TenantContext("tenant-a", "user-1", ("management", role))


@pytest.mark.req("REQ-054")
async def test_req054_an_employee_context_cannot_be_built_for_a_session() -> None:
    with pytest.raises(MissingTenantContextError):
        async with tenant_session(None, TenantContext("t", "u", ("employee",))):  # type: ignore[arg-type]
            pytest.fail("session opened")


@pytest.mark.req("REQ-054")
def test_req054_active_roles_still_pass() -> None:
    for roles in (("management",), ("admin",), ("management", "admin"), ("worker",)):
        assert TenantContext("tenant-a", "user-1", roles).roles == roles


@integration
@pytest.mark.req("REQ-054")
@pytest.mark.req("REQ-038")
def test_req054_req038_inactive_roles_see_no_person_in_the_entity_name_view(
    engine_for: Callable[[str], Engine], fx: Fixture
) -> None:
    app = engine_for("aiad_app")
    sql = "SELECT id FROM curated.v_entity_name WHERE kind = 'person'"
    assert col(read(app, Scope("management"), sql))  # control: Management sees persons
    for scope in (Scope("employee", person=fx.person), Scope("team_lead", teams=fx.team)):
        assert read(app, scope, sql) == []
