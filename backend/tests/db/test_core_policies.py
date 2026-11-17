from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from aiad.model.app import Base
from aiad.model.core import Person

pytestmark = pytest.mark.integration

TABLES = (
    "client",
    "project",
    "task",
    "person",
    "person_identity",
    "team",
    "team_member",
    "employment_contract",
    "absence",
    "time_entry",
    "budget",
    "invoice",
    "planned_billing",
    "internal_cost_rate",
)
NEVER_STORE = ("iban", "credit", "address", "birth", "salary", "absence_type", "description")

SEED = """
INSERT INTO core.client (id, tenant_id, source, source_id, name)
  VALUES ('PFX-0000-0000-0000-00000000c001', :t, 'moco', 'c1', 'Synthetic Client');
INSERT INTO core.project (id, tenant_id, source, source_id, client_id, name)
  VALUES ('PFX-0000-0000-0000-00000000b001', :t, 'moco', 'p1',
          'PFX-0000-0000-0000-00000000c001', 'Synthetic Project');
INSERT INTO core.task (id, tenant_id, source, source_id, project_id, name)
  VALUES ('PFX-0000-0000-0000-00000000a001', :t, 'moco', 't1',
          'PFX-0000-0000-0000-00000000b001', 'Synthetic Task');
INSERT INTO core.person (id, tenant_id, name, email)
  VALUES ('PFX-0000-0000-0000-00000000d001', :t, 'Test Person', 'p@example.invalid');
INSERT INTO core.person_identity (tenant_id, person_id, source, external_id)
  VALUES (:t, 'PFX-0000-0000-0000-00000000d001', 'moco', 'u1');
INSERT INTO core.team (id, tenant_id, name)
  VALUES ('PFX-0000-0000-0000-00000000e001', :t, 'Synthetic Team');
INSERT INTO core.team_member (tenant_id, team_id, person_id)
  VALUES (:t, 'PFX-0000-0000-0000-00000000e001', 'PFX-0000-0000-0000-00000000d001');
INSERT INTO core.employment_contract (tenant_id, source, source_id, person_id, valid_from,
    weekly_target_hours)
  VALUES (:t, 'moco', 'e1', 'PFX-0000-0000-0000-00000000d001', '2026-01-01', 40);
INSERT INTO core.absence (tenant_id, source, source_id, person_id, starts_on, ends_on)
  VALUES (:t, 'moco', 'a1', 'PFX-0000-0000-0000-00000000d001', '2026-02-02', '2026-02-03');
INSERT INTO core.time_entry (tenant_id, source, source_id, person_id, project_id, task_id,
    entry_date, hours, billable)
  VALUES (:t, 'moco', 'te1', 'PFX-0000-0000-0000-00000000d001',
          'PFX-0000-0000-0000-00000000b001', 'PFX-0000-0000-0000-00000000a001',
          '2026-02-02', 7.5, true);
INSERT INTO core.budget (tenant_id, source, source_id, project_id, budget_hours)
  VALUES (:t, 'moco', 'b1', 'PFX-0000-0000-0000-00000000b001', 100);
INSERT INTO core.invoice (tenant_id, source, source_id, client_id, invoice_date, net_amount)
  VALUES (:t, 'moco', 'i1', 'PFX-0000-0000-0000-00000000c001', '2026-02-28', 1000);
INSERT INTO core.planned_billing (tenant_id, source, source_id, project_id, period_month, amount)
  VALUES (:t, 'moco', 'pb1', 'PFX-0000-0000-0000-00000000b001', '2026-03-01', 500);
INSERT INTO core.internal_cost_rate (tenant_id, person_id, valid_from, hourly_cost)
  VALUES (:t, 'PFX-0000-0000-0000-00000000d001', '2026-01-01', 60);
"""
SET_CONTEXT = "SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    """Superuser connection with synthetic rows for two tenants, always rolled back."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        for tenant in ("code-invention", "ew-tec"):
            for statement in SEED.replace("PFX", _tag(tenant)).split(";"):
                if statement.strip():
                    connection.execute(text(statement), {"t": tenant})
        yield connection
        connection.rollback()
    engine.dispose()


def _tag(tenant: str) -> str:
    return "00000001" if tenant == "code-invention" else "00000002"


def _as(conn: Connection, role: str, tenant: str | None, roles: str = "") -> None:
    conn.execute(text(f"SET LOCAL ROLE {role}"))
    if tenant is not None:
        conn.execute(text(SET_CONTEXT), {"t": tenant, "r": roles})


def _as_owner(conn: Connection, tenant: str, roles: str) -> None:
    # The owner cannot call set_config; the session settings come from the API connection.
    conn.execute(text("RESET ROLE"))
    conn.execute(text(SET_CONTEXT), {"t": tenant, "r": roles})
    conn.execute(text("SET LOCAL ROLE aiad_curated_owner"))


def _count(conn: Connection, table: str) -> int:
    count: int = conn.execute(text(f"SELECT count(*) FROM core.{table}")).scalar_one()  # noqa: S608
    return count


@pytest.mark.req("REQ-016")
@pytest.mark.parametrize("table", TABLES)
def test_req016_core_tables_have_not_null_tenant_forced_rls_and_no_all_policy(
    conn: Connection, table: str
) -> None:
    enabled, forced, not_null = conn.execute(
        text(
            "SELECT c.relrowsecurity, c.relforcerowsecurity,"
            " (SELECT a.attnotnull FROM pg_attribute a"
            "   WHERE a.attrelid = c.oid AND a.attname = 'tenant_id')"
            " FROM pg_class c WHERE c.oid = to_regclass(:t)"
        ),
        {"t": f"core.{table}"},
    ).one()
    assert (enabled, forced, not_null) == (True, True, True)
    cmds = conn.execute(
        text("SELECT cmd FROM pg_policies WHERE schemaname = 'core' AND tablename = :t"),
        {"t": table},
    ).scalars()
    assert sorted(cmds) == ["DELETE", "INSERT", "SELECT", "SELECT", "UPDATE"]


@pytest.mark.req("REQ-016")
def test_req016_no_core_policy_uses_cmd_all(conn: Connection) -> None:
    count = conn.execute(
        text("SELECT count(*) FROM pg_policies WHERE schemaname = 'core' AND cmd = 'ALL'")
    ).scalar_one()
    assert count == 0


@pytest.mark.req("REQ-016")
def test_req016_models_match_the_migrated_columns(conn: Connection) -> None:
    inspector = inspect(conn)
    models = [t for t in Base.metadata.sorted_tables if t.schema == "core"]
    assert {t.name for t in models} == set(TABLES)
    for table in models:
        db_columns = {c["name"] for c in inspector.get_columns(table.name, schema="core")}
        assert {c.name for c in table.columns} == db_columns
    assert Person.__table__.schema == "core"


@pytest.mark.req("REQ-016")
def test_req016_period_indexes_lead_with_tenant_id(conn: Connection) -> None:
    expected = {
        ("time_entry", "time_entry_date_person_idx"): ["tenant_id", "entry_date", "person_id"],
        ("absence", "absence_period_idx"): ["tenant_id", "starts_on", "person_id"],
        ("invoice", "invoice_date_idx"): ["tenant_id", "invoice_date"],
        ("planned_billing", "planned_billing_period_idx"): ["tenant_id", "period_month"],
        ("employment_contract", "employment_contract_period_idx"): [
            "tenant_id",
            "valid_from",
            "person_id",
        ],
    }
    inspector = inspect(conn)
    for (table, name), columns in expected.items():
        found = {i["name"]: i["column_names"] for i in inspector.get_indexes(table, schema="core")}
        assert found.get(name) == columns


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_admin_only_context_reads_zero_rows(conn: Connection, table: str) -> None:
    _as_owner(conn, "code-invention", "admin")
    assert _count(conn, table) == 0


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_missing_roles_setting_reads_zero_rows(conn: Connection, table: str) -> None:
    _as_owner(conn, "code-invention", "")
    assert _count(conn, table) == 0


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_management_reads_its_own_tenant_rows(conn: Connection, table: str) -> None:
    _as_owner(conn, "code-invention", "admin,management")
    assert _count(conn, table) >= 1


@pytest.mark.req("REQ-053")
def test_req053_internal_cost_rate_is_hidden_from_non_management(conn: Connection) -> None:
    _as_owner(conn, "code-invention", "employee")
    assert _count(conn, "internal_cost_rate") == 0
    _as_owner(conn, "code-invention", "management")
    rate = conn.execute(text("SELECT hourly_cost FROM core.internal_cost_rate")).scalar_one()
    assert rate == 60


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_management_sees_no_foreign_tenant_rows(conn: Connection, table: str) -> None:
    _as_owner(conn, "code-invention", "management")
    foreign = conn.execute(
        text(f"SELECT count(*) FROM core.{table} WHERE tenant_id <> 'code-invention'")  # noqa: S608
    ).scalar_one()
    assert foreign == 0


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("role", ["aiad_worker", "aiad_curated_owner"])
@pytest.mark.parametrize("table", TABLES)
def test_req066_no_tenant_set_reads_zero_rows(conn: Connection, role: str, table: str) -> None:
    _as(conn, role, None)
    assert _count(conn, table) == 0


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_curated_owner_reads_management_rows_only(conn: Connection, table: str) -> None:
    for roles, expected_rows in (("admin", False), ("management", True)):
        _as_owner(conn, "code-invention", roles)
        assert (_count(conn, table) >= 1) is expected_rows
    foreign = conn.execute(
        text(f"SELECT count(*) FROM core.{table} WHERE tenant_id <> 'code-invention'")  # noqa: S608
    ).scalar_one()
    assert foreign == 0


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("table", TABLES)
def test_req053_app_role_has_no_direct_read_on_core(conn: Connection, table: str) -> None:
    # Business data reaches aiad_app only through curated views (architecture 3.2/3.3).
    _as(conn, "aiad_app", "code-invention", "management")
    with pytest.raises(ProgrammingError, match="permission denied"):
        _count(conn, table)


@pytest.mark.req("REQ-053")
def test_req053_app_role_is_denied_on_internal_cost_rate(conn: Connection) -> None:
    _as(conn, "aiad_app", "code-invention", "management")
    with pytest.raises(ProgrammingError, match="permission denied for table internal_cost_rate"):
        conn.execute(text("SELECT hourly_cost FROM core.internal_cost_rate"))


@pytest.mark.req("REQ-066")
def test_req066_app_role_cannot_write_core_tables(conn: Connection) -> None:
    _as(conn, "aiad_app", "code-invention", "management")
    with pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("INSERT INTO core.team (tenant_id, name) VALUES ('code-invention', 'x')"))


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_worker_reads_only_the_job_tenant(conn: Connection, table: str) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    assert _count(conn, table) >= 1
    foreign = conn.execute(
        text(f"SELECT count(*) FROM core.{table} WHERE tenant_id <> 'code-invention'")  # noqa: S608
    ).scalar_one()
    assert foreign == 0


@pytest.mark.req("REQ-066")
def test_req066_worker_inserts_in_its_tenant_and_not_in_another(conn: Connection) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    insert = "INSERT INTO core.team (tenant_id, name) VALUES (:t, 'New Team')"
    conn.execute(text(insert), {"t": "code-invention"})
    with pytest.raises(ProgrammingError, match="row-level security"):
        conn.execute(text(insert), {"t": "ew-tec"})


@pytest.mark.req("REQ-066")
def test_req066_worker_update_and_delete_skip_foreign_rows(conn: Connection) -> None:
    _as(conn, "aiad_worker", "code-invention", "worker")
    updated = conn.execute(text("UPDATE core.team SET name = 'Renamed'")).rowcount
    deleted = conn.execute(text("DELETE FROM core.team_member")).rowcount
    assert (updated, deleted) == (1, 1)
    conn.execute(text("RESET ROLE"))
    other = conn.execute(text("SELECT name FROM core.team WHERE tenant_id = 'ew-tec'"))
    assert other.scalar_one() == "Synthetic Team"
    members = conn.execute(text("SELECT count(*) FROM core.team_member WHERE tenant_id = 'ew-tec'"))
    assert members.scalar_one() == 1


@pytest.mark.req("REQ-066")
def test_req066_child_row_cannot_reference_another_tenants_parent(conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        conn.execute(
            text(
                "INSERT INTO core.team_member (tenant_id, team_id, person_id) VALUES"
                " ('code-invention', '00000002-0000-0000-0000-00000000e001',"
                " '00000001-0000-0000-0000-00000000d001')"
            )
        )


@pytest.mark.req("REQ-077")
def test_req077_no_never_store_column_exists_in_core_tables(conn: Connection) -> None:
    names = conn.execute(
        text(
            "SELECT table_name || '.' || column_name FROM information_schema.columns"
            " WHERE table_schema = 'core'"
        )
    ).scalars()
    bad = [n for n in names if any(word in n for word in NEVER_STORE)]
    assert bad == []


@pytest.mark.req("REQ-077")
def test_req077_absence_stores_dates_only(conn: Connection) -> None:
    columns = {c["name"] for c in inspect(conn).get_columns("absence", schema="core")}
    assert columns == {
        "id",
        "tenant_id",
        "source",
        "source_id",
        "person_id",
        "starts_on",
        "ends_on",
    }


@pytest.mark.req("REQ-066")
def test_req066_empty_tenant_id_is_rejected(conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        conn.execute(text("INSERT INTO core.team (tenant_id, name) VALUES ('', 'x')"))
