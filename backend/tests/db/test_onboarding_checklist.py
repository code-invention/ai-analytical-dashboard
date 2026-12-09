"""Policies and the live-tenant migration rule of the onboarding checklist (AIAD-211, REQ-085)."""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import ProgrammingError

from db.conftest import alembic_config

pytestmark = pytest.mark.integration

SET_SESSION = "SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"
ROW = "INSERT INTO app.onboarding_checklist (tenant_id, contact_name) VALUES ('{t}', 'Synthetic')"


@pytest.fixture
def owner_conn(migrated_url: str) -> Iterator[Connection]:
    """Superuser connection, always rolled back; tests switch role with SET LOCAL ROLE."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        yield connection
        connection.rollback()
    engine.dispose()


def _as(conn: Connection, role: str, tenant: str, roles: str = "admin") -> None:
    conn.execute(text(SET_SESSION), {"t": tenant, "r": roles})  # aiad_ai cannot set it itself
    conn.execute(text(f"SET LOCAL ROLE {role}"))


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-085")
def test_req066_an_admin_reads_and_writes_only_the_row_of_its_tenant(
    owner_conn: Connection,
) -> None:
    owner_conn.execute(text(ROW.format(t="ew-tec")))
    owner_conn.execute(text(ROW.format(t="futurebrains")))
    _as(owner_conn, "aiad_app", "ew-tec")
    seen = owner_conn.execute(text("SELECT tenant_id FROM app.onboarding_checklist")).scalars()
    assert list(seen) == ["ew-tec"]
    updated = owner_conn.execute(
        text(
            "UPDATE app.onboarding_checklist SET contact_name = 'Other' WHERE tenant_id <> 'ew-tec'"
        )
    )
    assert updated.rowcount == 0
    with pytest.raises(ProgrammingError, match="row-level security"):
        owner_conn.execute(
            text("INSERT INTO app.onboarding_checklist (tenant_id) VALUES ('code-invention')")
        )


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-085")
@pytest.mark.parametrize("roles", ["management", ""])
def test_req066_a_user_without_the_admin_role_sees_and_writes_nothing(
    owner_conn: Connection, roles: str
) -> None:
    owner_conn.execute(text(ROW.format(t="ew-tec")))
    _as(owner_conn, "aiad_app", "ew-tec", roles)
    count = owner_conn.execute(text("SELECT count(*) FROM app.onboarding_checklist")).scalar_one()
    assert count == 0
    with pytest.raises(ProgrammingError, match="row-level security"):
        owner_conn.execute(
            text(ROW.format(t="ew-tec").replace("Synthetic", "x") + " ON CONFLICT DO NOTHING")
        )


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize("role", ["aiad_worker", "aiad_ai"])
def test_req066_the_worker_and_the_ai_role_have_no_access(
    owner_conn: Connection, role: str
) -> None:
    _as(owner_conn, role, "ew-tec")
    with pytest.raises(ProgrammingError, match="permission denied"):
        owner_conn.execute(text("SELECT 1 FROM app.onboarding_checklist"))


@pytest.mark.req("REQ-085")
def test_req085_the_complete_function_needs_the_admin_role_and_a_complete_row(
    owner_conn: Connection,
) -> None:
    owner_conn.execute(text(ROW.format(t="ew-tec")))
    _as(owner_conn, "aiad_app", "ew-tec")
    # The row is not complete: the status stays.
    assert owner_conn.execute(text("SELECT app.complete_onboarding()")).scalar_one() is False
    owner_conn.execute(text("UPDATE app.onboarding_checklist SET completed_at = now()"))
    assert owner_conn.execute(text("SELECT app.complete_onboarding()")).scalar_one() is True
    owner_conn.execute(text("RESET ROLE"))
    status = owner_conn.execute(text("SELECT status FROM app.tenant WHERE tenant_id = 'ew-tec'"))
    assert status.scalar_one() == "live"
    other = owner_conn.execute(
        text("SELECT status FROM app.tenant WHERE tenant_id = 'futurebrains'")
    )
    assert other.scalar_one() == "onboarding"


@pytest.mark.req("REQ-085")
def test_req085_the_complete_function_refuses_a_non_admin(owner_conn: Connection) -> None:
    owner_conn.execute(text(ROW.format(t="ew-tec")))
    owner_conn.execute(text("UPDATE app.onboarding_checklist SET completed_at = now()"))
    _as(owner_conn, "aiad_app", "ew-tec", "management")
    with pytest.raises(ProgrammingError, match="role admin required"):
        owner_conn.execute(text("SELECT app.complete_onboarding()"))


@pytest.mark.req("REQ-085")
def test_req085_the_upgrade_marks_a_tenant_with_a_connector_row_complete_and_live(
    owner_url: str,
) -> None:
    """Downgrade to 0055, add a connector row for one tenant, upgrade: only that tenant is live."""
    config = alembic_config(owner_url)
    command.downgrade(config, "0055")
    engine = create_engine(owner_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO app.connector (tenant_id, source) VALUES ('futurebrains', 'moco')"
                )
            )
        command.upgrade(config, "head")
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT t.tenant_id, t.status, c.completed_at IS NOT NULL AS complete"
                    " FROM app.tenant t LEFT JOIN app.onboarding_checklist c USING (tenant_id)"
                )
            ).all()
    finally:
        with engine.begin() as conn:
            conn.execute(
                text("DELETE FROM app.onboarding_checklist WHERE tenant_id = 'futurebrains'")
            )
            conn.execute(text("DELETE FROM app.connector WHERE tenant_id = 'futurebrains'"))
            conn.execute(
                text("UPDATE app.tenant SET status = 'onboarding' WHERE tenant_id = 'futurebrains'")
            )
        engine.dispose()
        command.upgrade(config, "head")
    state = {r.tenant_id: (r.status, r.complete) for r in rows}
    assert state["futurebrains"] == ("live", True)  # had a connector row
    assert state["ew-tec"] == ("onboarding", False)  # none: the checklist blocks it
    assert state["code-invention"] == ("live", True)
