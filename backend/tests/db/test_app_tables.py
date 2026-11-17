import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, DateTime, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from aiad.model.app import Base

pytestmark = pytest.mark.integration

TABLES = ("tenant", "tenant_group_map", "user_account", "web_session")
SET_TENANT = "SELECT set_config('app.tenant_id', :t, true)"
INSERT_SESSION = (
    "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
    " VALUES (decode(repeat('ab', 32), 'hex'), :t, :u, now() + interval '8 hours')"
)


def _as_app(conn: Connection, tenant: str | None) -> None:
    conn.execute(text("SET LOCAL ROLE aiad_app"))
    if tenant is not None:
        conn.execute(text(SET_TENANT), {"t": tenant})


@pytest.fixture
def owner_conn(migrated_url: str) -> Iterator[Connection]:
    """Superuser connection, always rolled back; tests switch role with SET LOCAL ROLE."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


def _make_user(conn: Connection, tenant: str) -> uuid.UUID:
    row = conn.execute(
        text(
            "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email, roles)"
            " VALUES (:t, :o, 'Test User', 'test.user@example.invalid', ARRAY['admin'])"
            " RETURNING user_id"
        ),
        {"t": tenant, "o": f"synthetic-{uuid.uuid4()}"},
    )
    user_id: uuid.UUID = row.scalar_one()
    return user_id


@pytest.mark.req("REQ-051")
@pytest.mark.req("REQ-085")
def test_req051_req085_migration_seeds_four_tenants(owner_conn: Connection) -> None:
    rows = owner_conn.execute(text("SELECT tenant_id, status, is_eval FROM app.tenant")).all()
    assert {r.tenant_id: (r.status, r.is_eval) for r in rows} == {
        "code-invention": ("live", False),
        "eval": ("live", True),
        "ew-tec": ("onboarding", False),
        "futurebrains": ("onboarding", False),
    }


@pytest.mark.req("REQ-051")
def test_req051_tenant_status_is_onboarding_or_live(owner_conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        owner_conn.execute(
            text("INSERT INTO app.tenant (tenant_id, display_name, status) VALUES ('x', 'X', 'no')")
        )


@pytest.mark.req("REQ-051")
@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO app.tenant_group_map VALUES ('code-invention', 'g-1', 'admin')",
        "UPDATE app.tenant_group_map SET role = 'admin'",
        "DELETE FROM app.tenant_group_map",
        "INSERT INTO app.tenant (tenant_id, display_name, status) VALUES ('x', 'X', 'live')",
    ],
)
def test_req051_aiad_app_cannot_write_registry_or_group_map(
    owner_conn: Connection, statement: str
) -> None:
    _as_app(owner_conn, "code-invention")
    with pytest.raises(ProgrammingError, match="permission denied"):
        owner_conn.execute(text(statement))


@pytest.mark.req("REQ-051")
def test_req051_group_map_role_check_rejects_inactive_roles(owner_conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        owner_conn.execute(
            text("INSERT INTO app.tenant_group_map VALUES ('code-invention', 'g-1', 'employee')")
        )


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req066_pooled_connection_after_settings_end_sees_zero_rows(
    migrated_url: str, table: str
) -> None:
    engine = create_engine(migrated_url, pool_size=1, max_overflow=0)
    try:
        with engine.begin() as conn:
            user = _make_user(conn, "code-invention")
            conn.execute(text(INSERT_SESSION), {"t": "code-invention", "u": user})
            conn.execute(
                text("INSERT INTO app.tenant_group_map VALUES ('code-invention', 'g', 'admin')")
            )
        with engine.connect() as conn:
            conn.execute(text(SET_TENANT), {"t": "code-invention"})
            conn.commit()  # the setting ends with the transaction; the connection is reused
            current = conn.execute(text("SELECT current_setting('app.tenant_id', true)"))
            assert current.scalar() == ""
            _as_app(conn, None)
            assert conn.execute(text(f"SELECT count(*) FROM app.{table}")).scalar_one() == 0  # noqa: S608
            conn.rollback()
            _as_app(conn, "code-invention")
            assert conn.execute(text(f"SELECT count(*) FROM app.{table}")).scalar_one() == 1  # noqa: S608
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM app.web_session"))
            conn.execute(text("DELETE FROM app.user_account"))
            conn.execute(text("DELETE FROM app.tenant_group_map"))
        engine.dispose()


@pytest.mark.req("REQ-066")
def test_req066_tenant_context_limits_rows_and_blocks_foreign_writes(
    owner_conn: Connection,
) -> None:
    _make_user(owner_conn, "ew-tec")
    _as_app(owner_conn, "code-invention")
    tenants = owner_conn.execute(text("SELECT tenant_id FROM app.tenant")).scalars().all()
    assert tenants == ["code-invention"]
    assert owner_conn.execute(text("SELECT count(*) FROM app.user_account")).scalar_one() == 0
    with pytest.raises(ProgrammingError, match="row-level security"):
        _make_user(owner_conn, "ew-tec")


@pytest.mark.req("REQ-016")
@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("table", TABLES)
def test_req016_req066_tables_have_not_null_tenant_check_and_forced_rls(
    owner_conn: Connection, table: str
) -> None:
    info = owner_conn.execute(
        text(
            "SELECT c.relrowsecurity, c.relforcerowsecurity,"
            " (SELECT a.attnotnull FROM pg_attribute a"
            "   WHERE a.attrelid = c.oid AND a.attname = 'tenant_id'),"
            " (SELECT array_agg(ARRAY[pg_get_expr(p.polqual, p.polrelid),"
            "   pg_get_expr(p.polwithcheck, p.polrelid)]) FROM pg_policy p"
            "   WHERE p.polrelid = c.oid),"
            " (SELECT string_agg(pg_get_constraintdef(k.oid), ' ')"
            "   FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'c')"
            " FROM pg_class c WHERE c.oid = to_regclass(:t)"
        ),
        {"t": f"app.{table}"},
    ).one()
    enabled, forced, not_null, policies, checks = info
    assert (enabled, forced, not_null) == (True, True, True)
    assert policies
    nullif = "NULLIF(current_setting('app.tenant_id'::text, true), ''::text)"
    for using, with_check in policies:
        assert nullif in using
        assert with_check is None or nullif in with_check
    assert "tenant_id <> ''::text" in checks


@pytest.mark.req("REQ-066")
def test_req066_empty_tenant_id_is_rejected(owner_conn: Connection) -> None:
    with pytest.raises(IntegrityError):
        owner_conn.execute(text("INSERT INTO app.tenant_group_map VALUES ('', 'g', 'admin')"))


@pytest.mark.req("REQ-051")
def test_req051_session_id_is_stored_only_as_a_sha256_hash(owner_conn: Connection) -> None:
    columns = {c["name"] for c in inspect(owner_conn).get_columns("web_session", schema="app")}
    assert "session_hash" in columns
    assert "session_id" not in columns
    user = _make_user(owner_conn, "code-invention")
    with pytest.raises(IntegrityError):
        owner_conn.execute(
            text(
                "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
                " VALUES ('\\x00'::bytea, 'code-invention', :u, now())"
            ),
            {"u": user},
        )


@pytest.mark.req("REQ-051")
def test_req051_session_tenant_must_match_the_user_tenant(owner_conn: Connection) -> None:
    user = _make_user(owner_conn, "code-invention")
    with pytest.raises(IntegrityError):
        owner_conn.execute(text(INSERT_SESSION), {"t": "ew-tec", "u": user})


@pytest.mark.req("REQ-016")
def test_req016_models_match_the_migrated_columns(owner_conn: Connection) -> None:
    inspector = inspect(owner_conn)
    for table in (t for t in Base.metadata.sorted_tables if t.schema == "app"):
        db_columns = {c["name"] for c in inspector.get_columns(table.name, schema="app")}
        assert {c.name for c in table.columns} == db_columns
        for column in inspector.get_columns(table.name, schema="app"):
            model_type = table.columns[column["name"]].type
            if isinstance(column["type"], DateTime):
                assert getattr(model_type, "timezone", False) is column["type"].timezone
