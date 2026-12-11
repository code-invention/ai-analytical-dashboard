"""Row-level security of app.risk_threshold: Management of the tenant only (REQ-032, REQ-066)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError

pytestmark = pytest.mark.integration

_A, _B = "futurebrains", "ew-tec"


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        connection.execute(text("DELETE FROM app.risk_threshold"))
        connection.execute(
            text(
                "INSERT INTO app.risk_threshold (tenant_id, overdue_share_percent) VALUES"
                " (:a, 25), (:b, 30)"
            ),
            {"a": _A, "b": _B},
        )
        connection.commit()
        yield connection
        connection.rollback()
        connection.execute(text("DELETE FROM app.risk_threshold"))
        connection.commit()
    engine.dispose()


def _as(conn: Connection, role: str, tenant: str, roles: str) -> None:
    conn.execute(
        text("SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"),
        {"t": tenant, "r": roles},
    )
    conn.execute(text(f"SET LOCAL ROLE {role}"))


@pytest.mark.req("REQ-032")
def test_req032_management_reads_only_the_row_of_its_tenant(conn: Connection) -> None:
    _as(conn, "aiad_app", _A, "management")

    rows = conn.execute(text("SELECT tenant_id, overdue_share_percent FROM app.risk_threshold"))

    assert [(r[0], float(r[1])) for r in rows] == [(_A, 25.0)]


@pytest.mark.req("REQ-032")
@pytest.mark.parametrize("roles", ["admin", "", "sales"])
def test_req032_a_role_without_management_reads_no_row(conn: Connection, roles: str) -> None:
    _as(conn, "aiad_app", _A, roles)

    assert conn.execute(text("SELECT 1 FROM app.risk_threshold")).all() == []


@pytest.mark.req("REQ-032")
def test_req032_another_tenant_row_cannot_be_changed(conn: Connection) -> None:
    _as(conn, "aiad_app", _A, "management")

    changed = conn.execute(
        text("UPDATE app.risk_threshold SET overdue_share_percent = 99 WHERE tenant_id = :b"),
        {"b": _B},
    )

    assert changed.rowcount == 0


@pytest.mark.req("REQ-032")
def test_req032_a_role_without_management_cannot_change_or_delete(conn: Connection) -> None:
    _as(conn, "aiad_app", _A, "admin")

    assert (
        conn.execute(text("UPDATE app.risk_threshold SET overdue_share_percent = 99")).rowcount == 0
    )
    with pytest.raises(DBAPIError) as raised:
        conn.execute(text("DELETE FROM app.risk_threshold"))
    assert getattr(raised.value.orig, "sqlstate", None) == "42501"


@pytest.mark.req("REQ-032")
def test_req032_insert_for_another_tenant_or_without_management_is_refused(
    conn: Connection,
) -> None:
    conn.execute(text("DELETE FROM app.risk_threshold"))
    conn.commit()
    for tenant, roles in ((_A, "admin"), (_B, "management")):
        _as(conn, "aiad_app", _A, roles)
        with pytest.raises(DBAPIError) as raised:
            conn.execute(
                text("INSERT INTO app.risk_threshold (tenant_id) VALUES (:t)"), {"t": tenant}
            )
        assert getattr(raised.value.orig, "sqlstate", None) == "42501"
        conn.rollback()


@pytest.mark.req("REQ-032")
def test_req032_the_values_are_limited_to_1_to_100_percent(conn: Connection) -> None:
    conn.execute(text("SET LOCAL ROLE aiad_owner"))
    for column in ("overdue_share_percent", "sprint_completion_percent"):
        for bad in (0, 100.01):
            with pytest.raises(DBAPIError):
                conn.execute(
                    text(f"UPDATE app.risk_threshold SET {column} = :v"),  # noqa: S608
                    {"v": bad},
                )
            conn.rollback()
            conn.execute(text("SET LOCAL ROLE aiad_owner"))
