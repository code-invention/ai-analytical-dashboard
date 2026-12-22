"""Migration 0064 closes a pending proposal of the kind before (REQ-043). All data is synthetic."""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import Engine, create_engine, text

from db.conftest import alembic_config

pytestmark = pytest.mark.integration

TENANT = "futurebrains"
USER, BOARD, SESSION, PENDING, APPROVED = (
    f"00000000-0000-0000-0000-00000000640{n}" for n in range(5)
)
_SPEC = '{"spec_version": 1, "type": "kpi", "title": "Synthetic", "query": {"metric": "hours"}}'
_ROWS = {
    "t": TENANT,
    "u": USER,
    "b": BOARD,
    "s": SESSION,
    "p": PENDING,
    "a": APPROVED,
    "spec": _SPEC,
}
# One user with a dashboard and a chat, and two proposals of the kind before: one widget each.
_SEED = (
    "INSERT INTO app.user_account (user_id, tenant_id, entra_object_id, display_name, email,"
    " roles) VALUES (CAST(:u AS uuid), :t, :u, 'Synthetic', 's@example.test', ARRAY['management'])",
    "INSERT INTO app.dashboard (id, tenant_id, owner_id, title) VALUES (:b, :t, :u, 'Synthetic')",
    "INSERT INTO app.chat_session (id, tenant_id, owner_id) VALUES (:s, :t, :u)",
    "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id, dashboard_id, spec,"
    " spec_hash) VALUES (:p, :t, :u, :s, :b, CAST(:spec AS jsonb), repeat('a', 64))",
    "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id, dashboard_id, spec,"
    " spec_hash, status, approver_id, decided_at)"
    " VALUES (:a, :t, :u, :s, :b, CAST(:spec AS jsonb), repeat('b', 64), 'approved', :u, now())",
)
_WIPE = (
    "DELETE FROM app.audit_event WHERE tenant_id = :t AND tool_name = 'propose_widget'",
    "DELETE FROM app.widget_proposal WHERE id IN (:p, :a)",
    "DELETE FROM app.chat_session WHERE id = :s",
    "DELETE FROM app.dashboard WHERE id = :b",
    "DELETE FROM app.user_account WHERE user_id = :u",
)


@pytest.fixture
def superuser(owner_url: str, migrated_url: str) -> Iterator[Engine]:
    """An engine that reads and writes the rows of every tenant; the test rows go after it."""
    engine = create_engine(migrated_url)
    yield engine
    with engine.begin() as conn:
        for statement in _WIPE:
            conn.execute(text(statement), _ROWS)
    engine.dispose()


@pytest.mark.req("REQ-043")
def test_req043_the_upgrade_closes_a_pending_proposal_of_the_kind_before(
    superuser: Engine, owner_url: str
) -> None:
    """The tool that waits for such a proposal is gone, so nobody can decide it after 0064."""
    config = alembic_config(owner_url)
    command.downgrade(config, "0063")
    try:
        with superuser.begin() as conn:
            for statement in _SEED:
                conn.execute(text(statement), _ROWS)
    finally:
        command.upgrade(config, "head")

    with superuser.connect() as conn:
        proposals = conn.execute(
            text(
                "SELECT id::text, status, approver_id IS NULL, decided_at IS NOT NULL"
                " FROM app.widget_proposal WHERE id IN (:p, :a) ORDER BY id"
            ),
            _ROWS,
        ).all()
        audit = conn.execute(
            text(
                "SELECT user_id, step_type, input_summary, status FROM app.audit_event"
                " WHERE tenant_id = :t AND tool_name = 'propose_widget'"
            ),
            _ROWS,
        ).all()

    # The pending one is closed with no approver; the decided one stays as it was.
    assert [tuple(row) for row in proposals] == [
        (PENDING, "rejected", True, True),
        (APPROVED, "approved", False, True),
    ]
    assert [tuple(row) for row in audit] == [
        (USER, "approval", f"proposal {PENDING} closed by migration 0064", "ok")
    ]
