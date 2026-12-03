"""The agent credential function app.agent_source_credential (AIAD-304), synthetic data."""

import base64
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.agent.tools.live_lookup import UNAVAILABLE, ConnectorLiveSource, _lookup
from aiad.config import Settings
from aiad.sync.credentials import CredentialError, seal
from aiad.sync.factories import make_agent_open_connector
from aiad.tenancy.context import TenantContext, tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration
A, B = "code-invention", "ew-tec"
KEY = base64.b64encode(bytes(range(32))).decode()
CALL = text("SELECT app.agent_source_credential(:s)")
MANAGER = TenantContext(A, "user-a", ("management",))
SETTINGS = Settings(aiad_env="dev", credentials_encryption_key=SecretStr(KEY))
JIRA_CONFIG = {"baseUrl": "https://acme.atlassian.net", "projects": ["SYN"]}


def blob(tenant: str, source: str) -> bytes:
    return seal(
        base64.b64decode(KEY),
        tenant,
        source,
        {"secret": f"synthetic-{tenant}-{source}", "account": "svc@example.invalid"},
    )


@pytest.fixture
def stored(migrated_url: str) -> Iterator[dict[tuple[str, str], bytes]]:  # noqa: F811
    # B holds a hubspot credential that A lacks: A must get NULL for it, not B's row.
    pairs = [(A, "jira"), (A, "notion"), (B, "jira"), (B, "hubspot")]
    rows = {(t, s): blob(t, s) for t, s in pairs}
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.connector_credential"))
        for (tenant, source), value in rows.items():
            conn.execute(
                text("INSERT INTO app.connector_credential VALUES (:t, :s, :b, now())"),
                {"t": tenant, "s": source, "b": value},
            )
    yield rows
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.connector_credential"))
        conn.execute(text("DELETE FROM app.connector WHERE source = 'jira'"))
    engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    yield engine
    await engine.dispose()


async def call(engine: AsyncEngine, context: TenantContext, source: str) -> Any:
    async with tenant_session(engine, context) as session:
        return (await session.execute(CALL, {"s": source})).scalar_one()


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-070")
async def test_req039_returns_only_the_ciphertext_of_the_session_tenant_and_source(
    app_engine: AsyncEngine, stored: dict[tuple[str, str], bytes]
) -> None:
    assert bytes(await call(app_engine, MANAGER, "jira")) == stored[(A, "jira")]
    other = TenantContext(B, "user-b", ("management",))
    assert bytes(await call(app_engine, other, "jira")) == stored[(B, "jira")]


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-070")
@pytest.mark.parametrize("source", ["hubspot", "moco"])
async def test_req039_req070_a_source_stored_only_for_another_tenant_or_nowhere_gives_null(
    app_engine: AsyncEngine, stored: dict[tuple[str, str], bytes], source: str
) -> None:
    assert await call(app_engine, MANAGER, source) is None


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-070")
@pytest.mark.parametrize("source", ["github", "", "JIRA", "jira' OR 1=1 --"])
async def test_req039_req070_an_unknown_source_is_refused(
    app_engine: AsyncEngine, stored: dict[tuple[str, str], bytes], source: str
) -> None:
    with pytest.raises(DBAPIError, match="unknown source") as error:
        await call(app_engine, MANAGER, source)
    assert error.value.orig.sqlstate == "22023"  # type: ignore[union-attr]


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize("roles", [("admin",), ("auditor",), ()])
async def test_req070_a_session_without_the_management_role_is_refused(
    app_engine: AsyncEngine, stored: dict[tuple[str, str], bytes], roles: tuple[str, ...]
) -> None:
    with pytest.raises(DBAPIError, match="role management required") as error:
        await call(app_engine, TenantContext(A, "user-a", roles), "jira")
    assert error.value.orig.sqlstate == "42501"  # type: ignore[union-attr]


@pytest.mark.req("REQ-070")
async def test_req070_a_session_without_a_tenant_is_refused(
    app_engine: AsyncEngine, stored: dict[tuple[str, str], bytes]
) -> None:
    async with app_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.roles', 'management', true)"))
        with pytest.raises(DBAPIError, match="role management required") as error:
            await conn.execute(CALL, {"s": "jira"})
        assert error.value.orig.sqlstate == "42501"  # type: ignore[union-attr]


@pytest.mark.req("REQ-070")
async def test_req070_the_table_grants_and_policies_stay_as_they_were(
    app_engine: AsyncEngine,
    stored: dict[tuple[str, str], bytes],
    migrated_url: str,  # noqa: F811
) -> None:
    async with tenant_session(app_engine, MANAGER) as session:
        assert await session.scalar(text("SELECT count(*) FROM app.connector_credential")) == 0
    admin = TenantContext(A, "user-a", ("admin",))
    async with tenant_session(app_engine, admin) as session:
        assert await session.scalar(text("SELECT count(*) FROM app.connector_credential")) == 2
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        sql = (
            "SELECT p.prosecdef, p.proconfig, has_function_privilege('public', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_app', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_worker', p.oid, 'EXECUTE'),"
            " has_function_privilege('aiad_ai', p.oid, 'EXECUTE'), pg_get_userbyid(p.proowner)"
            " FROM pg_proc p WHERE p.proname = 'agent_source_credential'"
        )
        secdef, config, public, app, worker, ai, owner = conn.execute(text(sql)).one()
        policies = conn.execute(
            text("SELECT count(*) FROM pg_policies WHERE tablename = 'connector_credential'")
        ).scalar_one()
    engine.dispose()
    assert secdef is True
    assert any("pg_catalog" in c and "pg_temp" in c for c in config)
    assert (public, app, worker, ai, owner) == (False, True, False, False, "aiad_owner")
    assert policies == 4  # worker_select, admin_select, admin_insert, admin_update of 0011


@pytest.mark.req("REQ-039")
async def test_req039_the_agent_opens_a_connector_from_a_management_session(
    app_engine: AsyncEngine,
    stored: dict[tuple[str, str], bytes],
    migrated_url: str,  # noqa: F811
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'jira', CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps(JIRA_CONFIG)},
        )
    engine.dispose()
    open_connector = make_agent_open_connector(app_engine, SETTINGS)(MANAGER)
    async with open_connector(A, "jira") as connector:
        assert connector.describe().source == "jira"
    with pytest.raises(CredentialError):
        async with open_connector(B, "jira"):
            pass


@pytest.mark.req("REQ-039")
async def test_req039_no_row_a_function_error_or_a_bad_ciphertext_give_the_unavailable_text(
    app_engine: AsyncEngine,
    stored: dict[tuple[str, str], bytes],
    migrated_url: str,  # noqa: F811
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE app.connector_credential SET ciphertext = :b"
                " WHERE tenant_id = :t AND source = 'notion'"
            ),
            {"t": A, "b": bytes(40)},
        )
    engine.dispose()
    wrong_role = TenantContext(A, "user-a", ("admin",))
    for context, source in ((MANAGER, "hubspot"), (MANAGER, "notion"), (wrong_role, "jira")):
        live = ConnectorLiveSource(
            make_agent_open_connector(app_engine, SETTINGS)(context), A, source
        )
        assert await _lookup(live, source, "page", "x") == UNAVAILABLE
