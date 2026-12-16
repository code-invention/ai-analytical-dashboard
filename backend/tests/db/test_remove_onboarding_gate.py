"""Migration 0061 removes the onboarding checklist; a tenant is live by its stored access.

REQ-085 (changed by the Tech Lead on 2026-12-16) and REQ-041. All data is synthetic.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad import cli
from db.conftest import alembic_config

pytestmark = pytest.mark.integration

# The table and the function of migration 0056.
_OBJECTS = (
    "SELECT to_regclass('app.onboarding_checklist') IS NOT NULL,"
    " EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace"
    "         WHERE n.nspname = 'app' AND p.proname = 'complete_onboarding')"
)
_ACCESS = (
    "INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'moco');"
    "INSERT INTO app.connector_credential (tenant_id, source, ciphertext)"
    " VALUES (:t, 'moco', decode(repeat('00', 40), 'hex'))"
)


@pytest.fixture
def owner(owner_url: str, migrated_url: str) -> Iterator[Engine]:
    """Owner engine on the migrated database; the rows of a test are removed after it."""
    engine = create_engine(owner_url)
    yield engine
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM app.connector_credential WHERE tenant_id <> 'code-invention'")
        )
        conn.execute(text("DELETE FROM app.connector WHERE tenant_id <> 'code-invention'"))
        conn.execute(
            text(
                "UPDATE app.tenant SET status = 'onboarding'"
                " WHERE tenant_id IN ('ew-tec', 'futurebrains')"
            )
        )
    engine.dispose()


def _store_access(engine: Engine, tenant: str) -> None:
    with engine.begin() as conn:
        for statement in _ACCESS.split(";"):
            conn.execute(text(statement), {"t": tenant})


@pytest.mark.req("REQ-085")
def test_req085_the_checklist_table_and_its_function_are_gone(owner: Engine) -> None:
    with owner.connect() as conn:
        assert tuple(conn.execute(text(_OBJECTS)).one()) == (False, False)


@pytest.mark.req("REQ-085")
def test_req085_the_downgrade_restores_the_guard_and_keeps_a_connected_tenant_live(
    owner: Engine, owner_url: str
) -> None:
    """ew-tec stores access after 0061; the old guard must not lock it out after a downgrade."""
    config = alembic_config(owner_url)
    _store_access(owner, "ew-tec")
    try:
        command.downgrade(config, "0060")
        with owner.connect() as conn:
            objects = tuple(conn.execute(text(_OBJECTS)).one())
            rows = conn.execute(
                text(
                    "SELECT t.tenant_id, t.status, c.completed_at IS NOT NULL AS complete,"
                    " c.contact_name"
                    " FROM app.tenant t LEFT JOIN app.onboarding_checklist c USING (tenant_id)"
                    " WHERE t.tenant_id IN ('ew-tec', 'futurebrains')"
                )
            ).all()
    finally:
        command.upgrade(config, "head")
    state = {r.tenant_id: (r.status, r.complete, r.contact_name) for r in rows}
    assert objects == (True, True)
    assert state["ew-tec"] == ("live", True, "")  # stored access: live, no contact restored
    assert state["futurebrains"] == ("onboarding", False, None)
    with owner.connect() as conn:
        assert tuple(conn.execute(text(_OBJECTS)).one()) == (False, False)


@pytest.mark.req("REQ-041")
@pytest.mark.req("REQ-085")
async def test_req041_a_tenant_is_live_when_it_has_stored_access(
    owner: Engine, owner_url: str
) -> None:
    engine = create_async_engine(owner_url)
    try:
        before = await cli._live_tenant_keys(engine)
        with owner.connect() as conn:
            eval_tenant = conn.execute(
                text("SELECT tenant_id FROM app.tenant WHERE is_eval ORDER BY 1 LIMIT 1")
            ).scalar_one()
            status = conn.execute(
                text("SELECT status FROM app.tenant WHERE tenant_id = 'ew-tec'")
            ).scalar_one()
        _store_access(owner, "ew-tec")
        _store_access(owner, eval_tenant)
        after = await cli._live_tenant_keys(engine)
    finally:
        await engine.dispose()
    assert status == "onboarding"  # the status column plays no part
    assert "ew-tec" not in before
    assert "futurebrains" not in before
    assert "ew-tec" in after
    assert "futurebrains" not in after
    assert eval_tenant not in after  # an evaluation tenant is never live
    assert after == sorted(after)
