from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.eval.cases import load_management
from isolation.support import role_url

pytestmark = pytest.mark.integration

INSERT_RUN = (
    "INSERT INTO app.eval_run (run_id, tenant_id, set_name, case_id, passed, latency_ms,"
    " input_tokens, output_tokens, cost_usd, answer_text)"
    " VALUES (gen_random_uuid(), :t, :s, 'c1', true, 10, 1, 1, 0.01, :a)"
)


@pytest.fixture
def owner_conn(migrated_url: str) -> Iterator[Connection]:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


@pytest.mark.req("REQ-041")
def test_req041_the_table_rejects_answer_text_for_the_management_set(
    owner_conn: Connection,
) -> None:
    owner_conn.execute(text(INSERT_RUN), {"t": "eval", "s": "synthetic", "a": "an answer"})
    owner_conn.execute(text(INSERT_RUN), {"t": "code-invention", "s": "management", "a": None})
    with pytest.raises(IntegrityError):
        owner_conn.execute(text(INSERT_RUN), {"t": "code-invention", "s": "management", "a": "x"})


@pytest.mark.req("REQ-066")
def test_req066_the_worker_cannot_read_runs(owner_conn: Connection) -> None:
    owner_conn.execute(text(INSERT_RUN), {"t": "eval", "s": "synthetic", "a": None})
    owner_conn.execute(text("SET LOCAL ROLE aiad_worker"))
    owner_conn.execute(text("SELECT set_config('app.tenant_id', 'eval', true)"))
    with pytest.raises(DBAPIError, match="permission denied"):
        owner_conn.execute(text("SELECT tenant_id FROM app.eval_run"))


INSERT_CASE = (
    "INSERT INTO app.eval_case (tenant_id, case_id, kind, question, expected_number)"
    " VALUES ('code-invention', 'q1', 'number', 'How many?', 5)"
)


def _as(conn: Connection, role: str, tenant: str, roles: str = "") -> None:
    conn.execute(text(f"SET LOCAL ROLE {role}"))  # noqa: S608  # fixed role names
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"),
        {"t": tenant, "r": roles},
    )


def _count(conn: Connection, table: str) -> int:
    return int(conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())  # noqa: S608


@pytest.mark.req("REQ-066")
def test_req066_the_worker_cannot_insert_a_run_for_another_tenant(owner_conn: Connection) -> None:
    _as(owner_conn, "aiad_worker", "eval")
    owner_conn.execute(text(INSERT_RUN), {"t": "eval", "s": "synthetic", "a": None})
    with pytest.raises(DBAPIError, match="row-level security"):
        owner_conn.execute(text(INSERT_RUN), {"t": "ew-tec", "s": "synthetic", "a": None})


@pytest.mark.req("REQ-066")
def test_req066_the_worker_cannot_write_cases(owner_conn: Connection) -> None:
    _as(owner_conn, "aiad_worker", "code-invention")
    with pytest.raises(DBAPIError, match="permission denied"):
        owner_conn.execute(text(INSERT_CASE))


@pytest.mark.req("REQ-066")
def test_req066_the_app_reads_cases_only_as_management(owner_conn: Connection) -> None:
    owner_conn.execute(text(INSERT_CASE))
    owner_conn.execute(text("SET LOCAL ROLE aiad_app"))
    for roles, expected in (("admin", 0), ("", 0), ("management", 1)):
        owner_conn.execute(
            text(
                "SELECT set_config('app.tenant_id', 'code-invention', true),"
                " set_config('app.roles', :r, true)"
            ),
            {"r": roles},
        )
        assert _count(owner_conn, "app.eval_case") == expected, roles
    owner_conn.execute(text("SELECT set_config('app.tenant_id', 'ew-tec', true)"))
    assert _count(owner_conn, "app.eval_case") == 0


@pytest.mark.req("REQ-066")
def test_req066_the_app_reads_runs_as_management_or_admin(owner_conn: Connection) -> None:
    owner_conn.execute(text(INSERT_RUN), {"t": "code-invention", "s": "management", "a": None})
    owner_conn.execute(text("SET LOCAL ROLE aiad_app"))
    for roles, expected in (("admin", 1), ("management", 1), ("", 0)):
        owner_conn.execute(
            text(
                "SELECT set_config('app.tenant_id', 'code-invention', true),"
                " set_config('app.roles', :r, true)"
            ),
            {"r": roles},
        )
        assert _count(owner_conn, "app.eval_run") == expected, roles


@pytest.fixture
async def worker_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


@pytest.fixture
def seeded_cases(migrated_url: str) -> Iterator[None]:
    """Cases of two tenants, committed so the worker engine sees them; removed afterwards."""
    engine = create_engine(migrated_url)
    insert = text(
        "INSERT INTO app.eval_case (tenant_id, case_id, kind, question, expected_number)"
        " VALUES (:t, :c, 'number', 'How many?', 5)"
    )
    with engine.begin() as conn:
        conn.execute(insert, {"t": "code-invention", "c": "own-1"})
        conn.execute(insert, {"t": "ew-tec", "c": "other-1"})
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.eval_case WHERE case_id IN ('own-1', 'other-1')"))
    engine.dispose()


@pytest.mark.req("REQ-066")
async def test_req066_load_management_returns_only_the_current_tenants_cases(
    worker_engine: AsyncEngine, seeded_cases: None
) -> None:
    cases = await load_management(worker_engine, "code-invention")
    assert [case.id for case in cases] == ["own-1"]
    assert [case.id for case in await load_management(worker_engine, "ew-tec")] == ["other-1"]
