"""Checkpointer tables in schema agent (REQ-040, REQ-066, REQ-016), PostgreSQL 16 needed."""

import re
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path

import pytest
from langgraph.checkpoint.postgres.base import BasePostgresSaver
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from aiad.agent.checkpointer import open_checkpointer, thread_id
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_engine, role_url

pytestmark = pytest.mark.integration

TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations")
THREAD_TABLES = TABLES[:3]
PINNED_VERSION = "3.2.1"
TENANT_A, TENANT_B = "tenant-one", "tenant-two"
USER_A, USER_B = "user-a", "user-b"


@pytest.fixture
def app_engine(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = role_engine(migrated_url, "aiad_app")
    yield engine
    engine.dispose()


@pytest.fixture
def admin_conn(migrated_url: str) -> Iterator[Connection]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


@pytest.fixture
def admin_engine(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Superuser engine that seeds rows; the checkpoint table is emptied before and after."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM agent.checkpoints"))
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM agent.checkpoints"))
    engine.dispose()


def _as(conn: Connection, tenant: str, user: str) -> None:
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.user_id', :u, true)"),
        {"t": tenant, "u": user},
    )


def _insert_checkpoint(conn: Connection, thread: str) -> None:
    conn.execute(
        text(
            "INSERT INTO agent.checkpoints (thread_id, checkpoint_id, checkpoint)"
            " VALUES (:t, 'c1', '{}')"
        ),
        {"t": thread},
    )


@pytest.mark.req("REQ-066")
def test_req066_aiad_owner_owns_the_four_tables_and_forces_rls(admin_conn: Connection) -> None:
    rows = admin_conn.execute(
        text(
            "SELECT c.relname, pg_get_userbyid(c.relowner), c.relrowsecurity, c.relforcerowsecurity"
            " FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'agent' AND c.relkind = 'r' ORDER BY 1"
        )
    ).all()
    assert [tuple(r) for r in rows] == [(t, "aiad_owner", True, True) for t in sorted(TABLES)]


@pytest.mark.req("REQ-066")
def test_req066_aiad_app_has_only_dml_and_no_create_on_schema_agent(
    admin_conn: Connection,
) -> None:
    create = admin_conn.execute(
        text("SELECT has_schema_privilege('aiad_app', 'agent', 'CREATE')")
    ).scalar_one()
    assert create is False
    for table in THREAD_TABLES:
        granted = {
            r[0]
            for r in admin_conn.execute(
                text(
                    "SELECT privilege_type FROM information_schema.role_table_grants"
                    " WHERE grantee = 'aiad_app' AND table_schema = 'agent' AND table_name = :t"
                ),
                {"t": table},
            )
        }
        assert granted == {"SELECT", "INSERT", "UPDATE", "DELETE"}


@pytest.mark.req("REQ-066")
def test_req066_aiad_app_cannot_create_a_table_in_schema_agent(app_engine: Engine) -> None:
    with app_engine.connect() as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("CREATE TABLE agent.x ()"))


@pytest.mark.req("REQ-066")
def test_req066_aiad_app_cannot_touch_checkpoint_migrations(app_engine: Engine) -> None:
    with app_engine.connect() as conn, pytest.raises(ProgrammingError, match="permission denied"):
        conn.execute(text("SELECT v FROM agent.checkpoint_migrations"))


@pytest.mark.req("REQ-040")
@pytest.mark.req("REQ-066")
def test_req040_req066_user_sees_only_threads_with_own_prefix(
    admin_engine: Engine, app_engine: Engine
) -> None:
    own = thread_id(TENANT_A, USER_A, "s1")
    others = [
        thread_id(TENANT_A, USER_B, "s1"),
        thread_id(TENANT_B, USER_A, "s1"),
        f"{TENANT_A}x:{USER_A}:s1",
    ]
    with admin_engine.begin() as conn:
        for t in (own, *others):
            conn.execute(
                text(
                    "INSERT INTO agent.checkpoints (thread_id, checkpoint_id, checkpoint)"
                    " VALUES (:t, 'c1', '{}')"
                ),
                {"t": t},
            )
    with app_engine.begin() as conn:
        _as(conn, TENANT_A, USER_A)
        seen = conn.execute(text("SELECT thread_id FROM agent.checkpoints")).scalars().all()
    assert seen == [own]


@pytest.mark.req("REQ-066")
def test_req066_without_context_aiad_app_sees_no_row_and_cannot_write(
    admin_engine: Engine, app_engine: Engine
) -> None:
    with admin_engine.begin() as conn:
        _insert_checkpoint(conn, thread_id(TENANT_A, USER_A, "s1"))
    with app_engine.begin() as conn:
        assert conn.execute(text("SELECT count(*) FROM agent.checkpoints")).scalar() == 0
    with app_engine.connect() as conn, pytest.raises(DBAPIError, match="row-level security"):
        _insert_checkpoint(conn, thread_id(TENANT_A, USER_A, "s2"))


@pytest.mark.req("REQ-066")
def test_req066_aiad_app_cannot_write_a_foreign_thread(app_engine: Engine) -> None:
    with app_engine.connect() as conn:
        _as(conn, TENANT_A, USER_A)
        with pytest.raises(DBAPIError, match="row-level security"):
            _insert_checkpoint(conn, thread_id(TENANT_B, USER_A, "s1"))


@pytest.mark.req("REQ-040")
@pytest.mark.req("REQ-066")
async def test_req040_req066_library_saver_round_trips_under_the_policy(
    admin_engine: Engine,
    migrated_url: str,  # noqa: F811
) -> None:
    conninfo = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")
    config = {
        "configurable": {"thread_id": thread_id(TENANT_A, USER_A, "lib"), "checkpoint_ns": ""}
    }
    checkpoint = {
        "v": 1,
        "id": "00000000-0000-0000-0000-000000000001",
        "ts": "2026-01-01T00:00:00+00:00",
        "channel_values": {},
        "channel_versions": {},
        "versions_seen": {},
    }
    async with open_checkpointer(conninfo, TENANT_A, USER_A) as saver:
        await saver.aput(config, checkpoint, {}, {})  # type: ignore[arg-type]
        assert await saver.aget_tuple(config) is not None  # type: ignore[arg-type]
    async with open_checkpointer(conninfo, TENANT_A, USER_B) as other:
        assert await other.aget_tuple(config) is None  # type: ignore[arg-type]


@pytest.mark.req("REQ-066")
def test_req066_thread_id_rejects_empty_or_colon_parts() -> None:
    assert thread_id("t", "u", "s") == "t:u:s"
    for bad in (("", "u", "s"), ("t", "u:v", "s"), ("t", "u", "")):
        with pytest.raises(ValueError, match="non-empty"):
            thread_id(*bad)


@pytest.mark.req("REQ-066")
def test_req066_application_code_never_calls_setup() -> None:
    src = Path(__file__).resolve().parents[2] / "src" / "aiad"
    offenders = [
        p.name for p in src.rglob("*.py") if re.search(r"\.a?setup\(", p.read_text("utf-8"))
    ]
    assert offenders == []


def _columns(conn: Connection, schema: str, tables: tuple[str, ...]) -> list[tuple[object, ...]]:
    rows = conn.execute(
        text(
            "SELECT table_name, column_name, data_type, is_nullable, column_default"
            " FROM information_schema.columns WHERE table_schema = :s AND table_name = ANY(:t)"
            " ORDER BY table_name, column_name"
        ),
        {"s": schema, "t": list(tables)},
    ).all()
    return [tuple(r) for r in rows]


def _indexes(conn: Connection, schema: str) -> set[tuple[str, str]]:
    rows = conn.execute(
        text("SELECT tablename, indexdef FROM pg_indexes WHERE schemaname = :s"), {"s": schema}
    ).all()
    return {(t, d.replace(f"{schema}.", "S.")) for t, d in rows}


@pytest.mark.req("REQ-066")
def test_req066_tables_match_the_pinned_library_migrations(admin_conn: Connection) -> None:
    """Fails when the library version changes its DDL: add a new Alembic migration then."""
    assert version("langgraph-checkpoint-postgres") == PINNED_VERSION
    admin_conn.execute(text("CREATE SCHEMA agent_drift"))
    admin_conn.execute(text("SET LOCAL search_path TO agent_drift"))
    for statement in BasePostgresSaver.MIGRATIONS:
        # CONCURRENTLY cannot run inside a transaction; the plain index is the same object.
        admin_conn.exec_driver_sql(statement.replace("CONCURRENTLY ", "").replace("%", "%%"))
    last = admin_conn.execute(text("SELECT max(v) FROM agent.checkpoint_migrations")).scalar()
    assert last == len(BasePostgresSaver.MIGRATIONS) - 1
    assert _columns(admin_conn, "agent", TABLES[:3]) == _columns(
        admin_conn, "agent_drift", TABLES[:3]
    )
    assert _columns(admin_conn, "agent", TABLES[3:]) == _columns(
        admin_conn, "agent_drift", TABLES[3:]
    )
    assert _indexes(admin_conn, "agent") == _indexes(admin_conn, "agent_drift")
