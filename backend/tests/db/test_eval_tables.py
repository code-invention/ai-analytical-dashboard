from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import IntegrityError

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


@pytest.mark.req("REQ-041")
def test_req041_the_worker_reads_only_the_runs_of_its_tenant(owner_conn: Connection) -> None:
    owner_conn.execute(text(INSERT_RUN), {"t": "eval", "s": "synthetic", "a": None})
    owner_conn.execute(text(INSERT_RUN), {"t": "ew-tec", "s": "management", "a": None})
    owner_conn.execute(text("SET LOCAL ROLE aiad_worker"))
    owner_conn.execute(text("SELECT set_config('app.tenant_id', 'eval', true)"))
    rows = owner_conn.execute(text("SELECT tenant_id FROM app.eval_run")).scalars().all()
    assert rows == ["eval"]
