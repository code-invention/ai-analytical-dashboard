"""The definer functions of migration 0052 (AIAD-384, REQ-066, REQ-096), synthetic data."""

import hashlib
import uuid

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.integration

STORE = text("SELECT app.store_refreshed_token(:s, :old, :new)")
PURGE = text("SELECT app.purge_oauth_state()")
TENANT = "code-invention"


def _as(conn: Connection, role: str, tenant: str | None, roles: str = "") -> None:
    conn.execute(text("RESET ROLE"))
    conn.execute(text(f"SET LOCAL ROLE {role}"))
    conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant or ""})
    conn.execute(text("SELECT set_config('app.roles', :r, true)"), {"r": roles})


def _sqlstate(conn: Connection, statement: object, **params: object) -> str:
    with pytest.raises(DBAPIError) as error:
        with conn.begin_nested():
            conn.execute(statement, params)  # type: ignore[call-overload]
    return error.value.orig.sqlstate  # type: ignore[union-attr,no-any-return]


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-096")
def test_req066_the_functions_are_hardened_and_granted_as_the_adr_says(conn: Connection) -> None:
    rows = conn.execute(
        text(
            "SELECT p.proname, p.prosecdef, p.proconfig::text, pg_get_userbyid(p.proowner),"
            " has_function_privilege('public', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_app', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_worker', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_ai', p.oid, 'EXECUTE')"
            " FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
            " WHERE n.nspname = 'app'"
            " AND p.proname IN ('store_refreshed_token', 'purge_oauth_state') ORDER BY 1"
        )
    ).all()
    assert [r[0] for r in rows] == ["purge_oauth_state", "store_refreshed_token"]
    for name, definer, config, owner, public, app, worker, ai in rows:
        assert definer
        assert "search_path=pg_catalog, pg_temp" in config
        assert owner == "aiad_owner"
        assert public is False
        assert ai is False
        # The store function: worker and app. The purge function: worker only.
        assert (app, worker) == ((True, True) if name == "store_refreshed_token" else (False, True))


@pytest.mark.req("REQ-066")
def test_req066_the_store_function_refuses_a_null_tenant(conn: Connection) -> None:
    _as(conn, "aiad_app", None, "admin")
    assert _sqlstate(conn, STORE, s="notion", old=b"a", new=b"b") == "42501"


@pytest.mark.req("REQ-066")
def test_req066_the_store_function_refuses_a_caller_without_the_admin_or_management_role(
    conn: Connection,
) -> None:
    for roles in ("", "viewer"):
        _as(conn, "aiad_app", TENANT, roles)
        assert _sqlstate(conn, STORE, s="notion", old=b"a", new=b"b") == "42501"
    for roles in ("admin", "management"):
        _as(conn, "aiad_app", TENANT, roles)
        assert conn.execute(STORE, {"s": "notion", "old": b"a", "new": b"b"}).scalar_one() is False


@pytest.mark.req("REQ-066")
def test_req066_the_store_function_refuses_a_source_off_the_allowlist(conn: Connection) -> None:
    _as(conn, "aiad_app", TENANT, "admin")
    assert _sqlstate(conn, STORE, s="moco", old=b"a", new=b"b") == "22023"
    assert _sqlstate(conn, STORE, s=None, old=b"a", new=b"b") == "22023"


@pytest.mark.req("REQ-096")
@pytest.mark.req("REQ-066")
def test_req096_purge_deletes_only_expired_states_and_the_app_role_cannot_call_it(
    conn: Connection,
) -> None:
    conn.execute(
        text(
            "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email, roles)"
            " VALUES (:t, 'purge-test', 'Test User', 'test@example.test', ARRAY['admin'])"
        ),
        {"t": TENANT},
    )
    user = conn.execute(
        text("SELECT user_id FROM app.user_account WHERE entra_object_id = 'purge-test'")
    ).scalar_one()
    session = hashlib.sha256(uuid.uuid4().bytes).digest()
    conn.execute(
        text(
            "INSERT INTO app.web_session (session_hash, tenant_id, user_id, expires_at)"
            " VALUES (:h, :t, :u, now() + interval '1 hour')"
        ),
        {"h": session, "t": TENANT, "u": user},
    )
    fresh, old = (hashlib.sha256(uuid.uuid4().bytes).digest() for _ in range(2))
    for state, age in ((fresh, "1 minute"), (old, "11 minutes")):
        conn.execute(
            text(
                "INSERT INTO app.oauth_state (state_hash, session_hash, tenant_id, source,"
                " created_at) VALUES (:h, :s, :t, 'notion', now() - CAST(:age AS interval))"
            ),
            {"h": state, "s": session, "t": TENANT, "age": age},
        )
    _as(conn, "aiad_app", TENANT, "admin")
    assert _sqlstate(conn, PURGE) == "42501"
    _as(conn, "aiad_worker", None)
    assert conn.execute(PURGE).scalar_one() == 1
    conn.execute(text("RESET ROLE"))
    left = conn.execute(text("SELECT state_hash FROM app.oauth_state")).scalars().all()
    assert [bytes(h) for h in left] == [fresh]


# A stored ciphertext is longer than 28 bytes (the check of migration 0011).
OLD, NEW = b"o" * 29, b"n" * 29


def _seed_credential(conn: Connection, tenant: str, source: str, blob: bytes) -> None:
    conn.execute(
        text(
            "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
            " VALUES (:t, :s, :b, 'oauth') ON CONFLICT (tenant_id, source) DO UPDATE"
            " SET ciphertext = excluded.ciphertext, kind = 'oauth'"
        ),
        {"t": tenant, "s": source, "b": blob},
    )


def _blob(conn: Connection, tenant: str, source: str) -> bytes:
    conn.execute(text("RESET ROLE"))
    return bytes(
        conn.execute(
            text(
                "SELECT ciphertext FROM app.connector_credential"
                " WHERE tenant_id = :t AND source = :s"
            ),
            {"t": tenant, "s": source},
        ).scalar_one()
    )


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("source", ["notion", "asana", "jira", "hubspot"])
def test_req097_the_store_function_takes_each_source_of_the_allowlist(
    conn: Connection, source: str
) -> None:
    _seed_credential(conn, TENANT, source, OLD)
    # SET ROLE does not change session_user, so the test takes the path of the API role.
    _as(conn, "aiad_app", TENANT, "admin")
    assert conn.execute(STORE, {"s": source, "old": OLD, "new": NEW}).scalar_one() is True
    assert _blob(conn, TENANT, source) == NEW


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("source", ["moco", "teamos", "Asana", "", "asana "])
def test_req066_the_store_function_raises_22023_for_a_source_off_the_list(
    conn: Connection, source: str
) -> None:
    _as(conn, "aiad_app", TENANT, "admin")
    assert _sqlstate(conn, STORE, s=source, old=b"a", new=b"b") == "22023"


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("source", ["asana", "jira", "hubspot"])
def test_req066_a_store_for_tenant_a_changes_no_row_of_tenant_b(
    conn: Connection, source: str
) -> None:
    _seed_credential(conn, TENANT, source, OLD)
    _seed_credential(conn, "ew-tec", source, OLD)
    _as(conn, "aiad_app", TENANT, "admin")
    assert conn.execute(STORE, {"s": source, "old": OLD, "new": NEW}).scalar_one() is True
    assert _blob(conn, TENANT, source) == NEW
    assert _blob(conn, "ew-tec", source) == OLD
