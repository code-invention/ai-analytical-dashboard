"""Grants, policies and functions of the webhook tables (AIAD-200, REQ-014, REQ-066)."""

import re
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError

pytestmark = pytest.mark.integration

_A, _B = "futurebrains", "ew-tec"
_BLOB = b"x" * 40


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        connection.execute(text("DELETE FROM app.webhook_delivery"))
        connection.execute(text("DELETE FROM app.webhook_secret"))
        connection.execute(
            text(
                "INSERT INTO app.webhook_secret (tenant_id, source, ciphertext)"
                " VALUES (:a, 'jira', :c)"
            ),
            {"a": _A, "c": _BLOB},
        )
        connection.commit()
        yield connection
        connection.rollback()
        connection.execute(text("DELETE FROM app.webhook_delivery"))
        connection.execute(text("DELETE FROM app.webhook_secret"))
        connection.commit()
    engine.dispose()


def _as(conn: Connection, role: str, tenant: str | None = _A) -> None:
    conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant or ""})
    conn.execute(text(f"SET LOCAL ROLE {role}"))


def _denied(conn: Connection, sql: str, **params: object) -> None:
    with pytest.raises(DBAPIError) as raised:
        conn.execute(text(sql), params)
    assert getattr(raised.value.orig, "sqlstate", None) == "42501"


_INSERT = (
    "INSERT INTO app.webhook_delivery (tenant_id, source, delivery_id) VALUES (:t, 'jira', 'd1')"
)


@pytest.mark.req("REQ-014")
def test_req014_the_api_role_inserts_a_delivery_only_in_its_tenant(conn: Connection) -> None:
    _as(conn, "aiad_app")
    conn.execute(text(_INSERT), {"t": _A})
    with pytest.raises(DBAPIError):
        conn.execute(text(_INSERT), {"t": _B})


@pytest.mark.req("REQ-014")
def test_req014_the_replay_key_is_unique_and_a_repeat_inserts_nothing(conn: Connection) -> None:
    _as(conn, "aiad_app")
    sql = _INSERT + " ON CONFLICT DO NOTHING"

    assert conn.execute(text(sql), {"t": _A}).rowcount == 1
    assert conn.execute(text(sql), {"t": _A}).rowcount == 0


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM app.webhook_delivery",
        "UPDATE app.webhook_delivery SET delivery_id = 'x'",
        "DELETE FROM app.webhook_delivery",
        "SELECT * FROM app.webhook_secret",
        "INSERT INTO app.webhook_secret (tenant_id, source, ciphertext)"
        " VALUES ('futurebrains', 'hubspot', 'x')",
        "DELETE FROM app.webhook_secret",
    ],
)
@pytest.mark.parametrize("role", ["aiad_app", "aiad_worker"])
def test_req014_no_app_role_reads_or_changes_the_secret_or_the_delivery_beyond_insert(
    conn: Connection, role: str, sql: str
) -> None:
    _as(conn, role)
    _denied(conn, sql)


@pytest.mark.req("REQ-014")
def test_req014_the_lookup_serves_the_api_role_by_key_and_returns_the_sealed_secret(
    conn: Connection,
) -> None:
    key = conn.execute(
        text("SELECT webhook_key FROM app.tenant WHERE tenant_id = :t"), {"t": _A}
    ).scalar_one()
    _as(conn, "aiad_app", None)

    found = conn.execute(text("SELECT * FROM app.webhook_lookup('jira', :k)"), {"k": key}).all()
    other = conn.execute(text("SELECT * FROM app.webhook_lookup('hubspot', :k)"), {"k": key}).all()
    none = conn.execute(text("SELECT * FROM app.webhook_lookup('jira', 'nope')")).all()

    assert [(r[0], bytes(r[1])) for r in found] == [(_A, _BLOB)]
    assert [(r[0], r[1]) for r in other] == [(_A, None)]
    assert none == []


@pytest.mark.req("REQ-014")
def test_req014_the_worker_role_cannot_call_the_lookup_and_the_api_role_cannot_purge(
    conn: Connection,
) -> None:
    _as(conn, "aiad_worker", None)
    _denied(conn, "SELECT * FROM app.webhook_lookup('jira', 'k')")
    conn.rollback()
    _as(conn, "aiad_app", None)
    _denied(conn, "SELECT app.purge_webhook_delivery()")


@pytest.mark.req("REQ-014")
def test_req014_the_purge_deletes_entries_older_than_24_hours_in_every_tenant(
    conn: Connection,
) -> None:
    conn.execute(
        text(
            "INSERT INTO app.webhook_delivery (tenant_id, source, delivery_id, received_at)"
            " VALUES (:a, 'jira', 'old', now() - interval '25 hours'),"
            " (:b, 'hubspot', 'old', now() - interval '25 hours'),"
            " (:a, 'jira', 'new', now() - interval '23 hours')"
        ),
        {"a": _A, "b": _B},
    )
    _as(conn, "aiad_worker", None)

    assert conn.execute(text("SELECT app.purge_webhook_delivery()")).scalar_one() == 2


@pytest.mark.req("REQ-014")
def test_req014_every_tenant_has_a_distinct_opaque_key(conn: Connection) -> None:
    keys = conn.execute(text("SELECT webhook_key, tenant_id FROM app.tenant")).all()

    assert len({k for k, _ in keys}) == len(keys)
    assert all(re.fullmatch(r"[0-9a-f]{32}", k) and t not in k for k, t in keys)
