"""Migration 0046: only an Admin of the tenant deletes a credential row (AIAD-381, REQ-002)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError

from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_engine

pytestmark = pytest.mark.integration
A, B = "code-invention", "ew-tec"
SEED = (
    "INSERT INTO app.connector_credential"
    " VALUES (:t, 'jira', decode(repeat('ab', 40), 'hex'), now())"
)
# The policies read these settings: the app sets them per transaction (tenant_session).
SCOPE = "SELECT set_config('app.tenant_id', :t, true), set_config('app.roles', :r, true)"


@pytest.fixture
def seeded(migrated_url: str) -> Iterator[None]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.connector_credential"))
        for tenant in (A, B):
            conn.execute(text(SEED), {"t": tenant})
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.connector_credential"))
    engine.dispose()


def _delete(engine: Engine, tenant: str, roles: str, target: str = A) -> int:
    with engine.begin() as conn:
        conn.execute(text(SCOPE), {"t": tenant, "r": roles})
        result = conn.execute(
            text("DELETE FROM app.connector_credential WHERE tenant_id = :x"), {"x": target}
        )
        return result.rowcount


def _left(url: str) -> list[str]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = [r[0] for r in conn.execute(text("SELECT tenant_id FROM app.connector_credential"))]
    engine.dispose()
    return sorted(rows)


@pytest.mark.req("REQ-002")
def test_req002_an_admin_of_the_tenant_deletes_the_row(migrated_url: str, seeded: None) -> None:  # noqa: F811
    engine = role_engine(migrated_url, "aiad_app")
    assert _delete(engine, A, "admin") == 1
    engine.dispose()
    assert _left(migrated_url) == [B]


@pytest.mark.req("REQ-002")
@pytest.mark.parametrize("roles", ["management", "", "admin-like"])
def test_req002_a_non_admin_role_deletes_nothing(
    migrated_url: str,  # noqa: F811
    seeded: None,
    roles: str,
) -> None:
    engine = role_engine(migrated_url, "aiad_app")
    assert _delete(engine, A, roles) == 0
    engine.dispose()
    assert _left(migrated_url) == [A, B]


@pytest.mark.req("REQ-002")
def test_req002_an_admin_of_another_tenant_deletes_nothing(
    migrated_url: str,  # noqa: F811
    seeded: None,
) -> None:
    engine = role_engine(migrated_url, "aiad_app")
    assert _delete(engine, B, "admin", target=A) == 0
    engine.dispose()
    assert _left(migrated_url) == [A, B]


@pytest.mark.req("REQ-002")
def test_req002_the_worker_role_cannot_delete(migrated_url: str, seeded: None) -> None:  # noqa: F811
    engine = role_engine(migrated_url, "aiad_worker")
    with pytest.raises(DBAPIError, match="permission denied"):
        _delete(engine, A, "admin")
    engine.dispose()
    assert _left(migrated_url) == [A, B]
