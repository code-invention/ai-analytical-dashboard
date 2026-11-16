import importlib.util

import pytest
from alembic import command
from sqlalchemy import Connection, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, ProgrammingError

from .conftest import BACKEND, alembic_config

pytestmark = pytest.mark.integration

SET_CONFIG = "SELECT set_config('app.tenant_id', 'x', true)"
PRIVILEGE_CHECK = "SELECT has_table_privilege(:role, :tbl, :priv)"


def _migration_sql(name: str) -> str:
    path = BACKEND / "migrations" / "versions" / "0001_roles_schemas.py"
    spec = importlib.util.spec_from_file_location("migration_0001", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return str(getattr(module, name))


def _as(conn: Connection, role: str) -> None:
    conn.execute(text(f"SET LOCAL ROLE {role}"))


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
def test_req066_req067_aiad_ai_cannot_call_set_config(conn: Connection) -> None:
    _as(conn, "aiad_ai")
    with pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text(SET_CONFIG))


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("role", ["aiad_app", "aiad_worker", "aiad_owner"])
def test_req066_set_config_allowed_roles(conn: Connection, role: str) -> None:
    _as(conn, role)
    conn.execute(text(SET_CONFIG))


@pytest.mark.req("REQ-066")
def test_req066_set_config_not_executable_by_public(conn: Connection) -> None:
    sql = "SELECT has_function_privilege('public', :fn, 'EXECUTE')"
    fn = "pg_catalog.set_config(text,text,boolean)"
    assert conn.execute(text(sql), {"fn": fn}).scalar_one() is False


@pytest.mark.req("REQ-066")
def test_req066_revoke_check_fails_when_public_can_execute_set_config(conn: Connection) -> None:
    grant = "GRANT EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) TO PUBLIC"
    conn.execute(text(grant))
    with pytest.raises(DBAPIError, match="set_config is still executable by PUBLIC"):
        conn.execute(text(_migration_sql("_ASSERT_REVOKED")))


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    ("owner", "schema"),
    [("aiad_owner", "app"), ("aiad_owner", "curated"), ("aiad_curated_owner", "curated")],
)
def test_req067_new_function_is_not_executable_by_ai_or_app(
    conn: Connection, owner: str, schema: str
) -> None:
    _as(conn, owner)
    conn.execute(text(f"CREATE FUNCTION {schema}.f_probe() RETURNS int LANGUAGE sql AS 'SELECT 1'"))
    for role in ("aiad_ai", "aiad_app"):
        allowed = conn.execute(
            text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
            {"role": role, "fn": f"{schema}.f_probe()"},
        ).scalar_one()
        assert allowed is False


@pytest.mark.req("REQ-067")
def test_req067_new_curated_view_is_select_only_for_aiad_ai(conn: Connection) -> None:
    _as(conn, "aiad_curated_owner")
    conn.execute(text("CREATE VIEW curated.v_probe AS SELECT 1 AS x"))
    granted = {
        priv: conn.execute(
            text(PRIVILEGE_CHECK), {"role": "aiad_ai", "tbl": "curated.v_probe", "priv": priv}
        ).scalar_one()
        for priv in ("SELECT", "INSERT", "UPDATE", "DELETE")
    }
    assert granted == {"SELECT": True, "INSERT": False, "UPDATE": False, "DELETE": False}


@pytest.mark.req("REQ-067")
def test_req067_curated_view_over_owner_table_is_readable_by_aiad_ai(conn: Connection) -> None:
    _as(conn, "aiad_owner")
    conn.execute(text("CREATE TABLE curated.agg_probe (tenant_id uuid NOT NULL)"))
    _as(conn, "aiad_curated_owner")
    conn.execute(text("CREATE VIEW curated.v_agg_probe AS SELECT tenant_id FROM curated.agg_probe"))
    _as(conn, "aiad_ai")
    conn.execute(text("SELECT * FROM curated.v_agg_probe"))


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_cannot_log_in(conn: Connection) -> None:
    sql = "SELECT rolcanlogin FROM pg_roles WHERE rolname = 'aiad_ai'"
    assert conn.execute(text(sql)).scalar_one() is False


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_has_no_temporary_on_database(conn: Connection) -> None:
    sql = "SELECT has_database_privilege('aiad_ai', current_database(), 'TEMPORARY')"
    assert conn.execute(text(sql)).scalar_one() is False


@pytest.mark.req("REQ-066")
def test_req066_only_owner_bypasses_rls_and_none_is_superuser(conn: Connection) -> None:
    rows = conn.execute(
        text(
            "SELECT rolname, rolbypassrls, rolsuper FROM pg_roles "
            "WHERE rolname IN ('aiad_owner', 'aiad_app', 'aiad_worker', 'aiad_ai', "
            "'aiad_curated_owner') ORDER BY rolname"
        )
    ).all()
    assert [r.rolname for r in rows] == [
        "aiad_ai",
        "aiad_app",
        "aiad_curated_owner",
        "aiad_owner",
        "aiad_worker",
    ]
    assert [r.rolname for r in rows if r.rolbypassrls] == ["aiad_owner"]
    assert not any(r.rolsuper for r in rows)


@pytest.mark.req("REQ-016")
def test_req016_schemas_exist(conn: Connection) -> None:
    names = conn.execute(text("SELECT nspname FROM pg_namespace")).scalars().all()
    assert {"raw", "core", "curated", "app", "agent"} <= set(names)


@pytest.mark.req("REQ-067")
def test_req067_aiad_ai_reaches_curated_only(conn: Connection) -> None:
    usage = {
        schema: conn.execute(
            text("SELECT has_schema_privilege('aiad_ai', :s, 'USAGE')"), {"s": schema}
        ).scalar_one()
        for schema in ("raw", "core", "curated", "app", "agent", "public")
    }
    assert usage == {
        "raw": False,
        "core": False,
        "curated": True,
        "app": False,
        "agent": False,
        "public": False,
    }
    assert conn.execute(text("SELECT pg_has_role('aiad_app', 'aiad_ai', 'MEMBER')")).scalar_one()


@pytest.mark.req("REQ-067")
def test_req067_new_curated_table_is_select_only_for_aiad_ai(conn: Connection) -> None:
    _as(conn, "aiad_owner")
    conn.execute(text("CREATE TABLE curated.t_probe (tenant_id uuid NOT NULL)"))
    granted = {
        priv: conn.execute(
            text(PRIVILEGE_CHECK), {"role": "aiad_ai", "tbl": "curated.t_probe", "priv": priv}
        ).scalar_one()
        for priv in ("SELECT", "INSERT", "UPDATE", "DELETE")
    }
    assert granted == {"SELECT": True, "INSERT": False, "UPDATE": False, "DELETE": False}


@pytest.mark.req("REQ-066")
def test_req066_migration_downgrades_and_upgrades_again(owner_url: str) -> None:
    config = alembic_config(owner_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.mark.req("REQ-066")
def test_req066_migrate_job_builds_the_aiad_owner_url_from_the_environment(
    owner_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = make_url(owner_url)
    monkeypatch.setenv("AIAD_OWNER_DB_PASSWORD", str(url.password))
    monkeypatch.setenv("DATABASE_HOST", str(url.host))
    monkeypatch.setenv("DATABASE_PORT", str(url.port or 5432))
    monkeypatch.setenv("DATABASE_NAME", str(url.database))
    command.upgrade(alembic_config(), "head")
