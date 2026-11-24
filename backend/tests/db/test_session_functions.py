import hashlib
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, text

pytestmark = pytest.mark.integration

LOOKUP = "SELECT * FROM app.session_lookup(:h, now(), 60)"
LOGIN = (
    "SELECT * FROM app.login_create_session(:oid, 'Test User', 'test.user@example.invalid',"
    " CAST(:groups AS text[]), :h, now() + interval '8 hours')"
)


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        connection.execute(
            text(
                "INSERT INTO app.tenant_group_map VALUES"
                " ('code-invention', 'g-mgmt', 'management'),"
                " ('code-invention', 'g-admin', 'admin'),"
                " ('ew-tec', 'g-ew', 'admin')"
            )
        )
        connection.execute(text("SET LOCAL ROLE aiad_app"))  # no tenant context is set
        yield connection
        connection.rollback()
    engine.dispose()


def _hash() -> bytes:
    return hashlib.sha256(uuid.uuid4().bytes).digest()


@pytest.mark.req("REQ-050")
@pytest.mark.req("REQ-052")
def test_req050_req052_login_maps_groups_to_tenant_and_roles(conn: Connection) -> None:
    h = _hash()
    row = conn.execute(
        text(LOGIN), {"oid": "o-1", "groups": ["g-admin", "g-mgmt", "g-unknown"], "h": h}
    ).one()
    assert row.out_tenant_id == "code-invention"
    assert row.out_roles == ["admin", "management"]
    found = conn.execute(text(LOOKUP), {"h": h}).one()
    assert (found.out_tenant_id, found.out_user_id, found.out_roles) == tuple(row)


@pytest.mark.req("REQ-052")
def test_req052_second_login_updates_roles_and_keeps_the_user(conn: Connection) -> None:
    first = conn.execute(text(LOGIN), {"oid": "o-2", "groups": ["g-admin"], "h": _hash()}).one()
    second = conn.execute(text(LOGIN), {"oid": "o-2", "groups": ["g-mgmt"], "h": _hash()}).one()
    assert second.out_user_id == first.out_user_id
    assert second.out_roles == ["management"]


@pytest.mark.req("REQ-052")
def test_req052_user_without_a_mapped_group_gets_no_session(conn: Connection) -> None:
    h = _hash()
    assert conn.execute(text(LOGIN), {"oid": "o-3", "groups": ["g-nope"], "h": h}).all() == []
    assert conn.execute(text(LOOKUP), {"h": h}).all() == []


@pytest.mark.req("REQ-050")
def test_req050_lookup_ignores_unknown_and_expired_sessions(conn: Connection) -> None:
    h = _hash()
    conn.execute(text(LOGIN), {"oid": "o-4", "groups": ["g-ew"], "h": h})
    assert conn.execute(text(LOOKUP), {"h": _hash()}).all() == []
    conn.execute(text("RESET ROLE"))
    conn.execute(text("UPDATE app.web_session SET expires_at = now() - interval '1 second'"))
    conn.execute(text("SET LOCAL ROLE aiad_app"))
    assert conn.execute(text(LOOKUP), {"h": h}).all() == []


@pytest.mark.req("REQ-066")
def test_req066_tables_stay_closed_without_a_tenant_and_only_aiad_app_may_call(
    conn: Connection,
) -> None:
    conn.execute(text(LOGIN), {"oid": "o-5", "groups": ["g-ew"], "h": _hash()})
    assert conn.execute(text("SELECT count(*) FROM app.web_session")).scalar_one() == 0
    assert conn.execute(text("SELECT count(*) FROM app.user_account")).scalar_one() == 0
    conn.execute(text("RESET ROLE"))
    rows = conn.execute(
        text(
            "SELECT p.proname, p.prosecdef, p.proconfig::text,"
            " has_function_privilege('aiad_app', p.oid, 'EXECUTE') AS app_ok,"
            " has_function_privilege('aiad_worker', p.oid, 'EXECUTE') AS worker_ok,"
            " has_function_privilege('aiad_ai', p.oid, 'EXECUTE') AS ai_ok"
            " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
            " WHERE n.nspname = 'app' AND p.proname IN ('session_lookup', 'login_create_session')"
        )
    ).all()
    assert len(rows) == 2
    for row in rows:
        assert row.prosecdef
        assert "search_path=pg_catalog, pg_temp" in row.proconfig
        assert (row.app_ok, row.worker_ok, row.ai_ok) == (True, False, False)
