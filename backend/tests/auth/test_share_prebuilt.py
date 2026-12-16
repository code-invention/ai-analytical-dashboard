"""The standard dashboards are shared with a Management user at the first sign-in (AIAD-386)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from structlog.testing import capture_logs

from aiad.auth.roles import switch_tenant
from aiad.auth.session import (
    Identity,
    create_login_session,
    hash_session_id,
    lookup_session,
    new_session_id,
)
from aiad.tenancy.context import TenantContext, tenant_session
from auth.test_session import engine  # noqa: F401  (aiad_app engine and mapped group)
from db.conftest import migrated_url  # noqa: F401
from sync.conftest import role_url

TENANT = "code-invention"
SHARES = (
    "SELECT count(*) FROM app.dashboard_share s JOIN app.user_account u ON u.user_id = s.user_id"
    " WHERE u.entra_object_id = :o"
)
pytestmark = pytest.mark.integration


@pytest.fixture
def prebuilt(migrated_url: str) -> Iterator[str]:  # noqa: F811
    """Both standard dashboards of the tenant, owned by the system user, plus an admin group."""
    owner = create_engine(migrated_url)
    with owner.begin() as c:
        # Rows that exist before the fixture are not ours: the teardown leaves them alone.
        before = set(
            c.scalars(
                text(
                    "SELECT user_id FROM app.user_account"
                    " WHERE entra_object_id IN ('share-owner', 'system:prebuilt-dashboards')"
                )
            )
        )
        c.execute(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES (:t, 'share-owner', 'O', 'o@example.invalid', '{}')"
                " ON CONFLICT DO NOTHING"
            ),
            {"t": TENANT},
        )
        owner_id = c.scalar(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES (:t, 'system:prebuilt-dashboards', 'P', 'p@system.invalid', '{}')"
                " ON CONFLICT (tenant_id, entra_object_id) DO UPDATE SET display_name = 'P'"
                " RETURNING user_id"
            ),
            {"t": TENANT},
        )
        for title in ("Management Overview", "Second system dashboard"):
            c.execute(
                text("INSERT INTO app.dashboard (tenant_id, owner_id, title) VALUES (:t, :o, :n)"),
                {"t": TENANT, "o": owner_id, "n": title},
            )
        c.execute(
            text(
                "INSERT INTO app.tenant_group_map VALUES (:t, 'g-share-admin', 'admin')"
                " ON CONFLICT DO NOTHING"
            ),
            {"t": TENANT},
        )
        # Not shareable: an ordinary user's dashboard, and a system dashboard of another tenant.
        c.execute(
            text(
                "INSERT INTO app.dashboard (tenant_id, owner_id, title)"
                " SELECT :t, user_id, 'Ordinary' FROM app.user_account"
                " WHERE entra_object_id = 'share-owner'"
            ),
            {"t": TENANT},
        )
        other = c.scalar(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES ('ew-tec', 'system:prebuilt-dashboards', 'P', 'p@system.invalid',"
                " '{}') ON CONFLICT (tenant_id, entra_object_id) DO UPDATE SET display_name = 'P'"
                " RETURNING user_id"
            )
        )
        c.execute(
            text(
                "INSERT INTO app.tenant_group_map VALUES"
                " ('ew-tec', 'g-share-mgmt-ew', 'management') ON CONFLICT DO NOTHING"
            )
        )
        c.execute(
            text(
                "INSERT INTO app.dashboard (tenant_id, owner_id, title)"
                " VALUES ('ew-tec', :o, 'Management Overview')"
            ),
            {"o": other},
        )
    yield migrated_url
    with owner.begin() as c:
        c.execute(text("DELETE FROM app.tenant_group_map WHERE group_object_id LIKE 'g-share-%'"))
        c.execute(text("DELETE FROM app.user_account WHERE entra_object_id LIKE 'share-m%'"))
        c.execute(text("DELETE FROM app.user_account WHERE entra_object_id LIKE 'share-a%'"))
        c.execute(
            text(
                "DELETE FROM app.user_account WHERE entra_object_id IN"
                " ('share-owner', 'system:prebuilt-dashboards') AND user_id <> ALL(:keep)"
            ),
            {"keep": list(before)},
        )
    owner.dispose()


def _shares(url: str, oid: str) -> int:
    owner = create_engine(url)
    with owner.connect() as c:
        count = c.scalar(text(SHARES), {"o": oid})
    owner.dispose()
    return int(count or 0)


async def _login(eng: AsyncEngine, oid: str, group: str) -> None:
    identity = Identity(oid, "Test User", "t@example.invalid", (group,))
    assert await create_login_session(eng, identity, hash_session_id(new_session_id()), 8)


@pytest.mark.req("REQ-094")
async def test_req094_first_sign_in_shares_both_dashboards_once(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    await _login(engine, "share-m1", "g-mgmt")
    assert _shares(prebuilt, "share-m1") == 2
    await _login(engine, "share-m1", "g-mgmt")
    assert _shares(prebuilt, "share-m1") == 2


@pytest.mark.req("REQ-052")
async def test_req052_user_without_management_role_gets_no_share(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    await _login(engine, "share-a1", "g-share-admin")
    assert _shares(prebuilt, "share-a1") == 0


@pytest.mark.req("REQ-052")
async def test_req052_direct_call_with_admin_only_session_shares_nothing(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    await _login(engine, "share-a2", "g-share-admin")
    owner = create_engine(prebuilt)
    with owner.connect() as c:
        user_id = str(
            c.scalar(
                text("SELECT user_id FROM app.user_account WHERE entra_object_id = 'share-a2'")
            )
        )
    owner.dispose()
    async with tenant_session(engine, TenantContext(TENANT, user_id, ("admin",))) as session:
        assert await session.scalar(text("SELECT app.share_prebuilt_dashboards()")) == 0
    assert _shares(prebuilt, "share-a2") == 0


@pytest.mark.req("REQ-052")
async def test_req052_session_claiming_management_for_an_admin_only_user_shares_nothing(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    await _login(engine, "share-a3", "g-share-admin")
    owner = create_engine(prebuilt)
    with owner.connect() as c:
        user_id = str(
            c.scalar(
                text("SELECT user_id FROM app.user_account WHERE entra_object_id = 'share-a3'")
            )
        )
    owner.dispose()
    async with tenant_session(engine, TenantContext(TENANT, user_id, ("management",))) as session:
        assert await session.scalar(text("SELECT app.share_prebuilt_dashboards()")) == 0
    assert _shares(prebuilt, "share-a3") == 0


@pytest.mark.req("REQ-052")
async def test_req052_call_without_a_session_context_returns_zero(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,  # noqa: ARG001
) -> None:
    async with engine.begin() as conn:
        assert await conn.scalar(text("SELECT app.share_prebuilt_dashboards()")) == 0


@pytest.mark.req("REQ-052")
async def test_req052_worker_role_cannot_execute_the_function(prebuilt: str) -> None:
    worker = create_async_engine(role_url(prebuilt, "aiad_worker"), pool_size=1)
    try:
        async with worker.connect() as conn:
            with pytest.raises(DBAPIError, match="permission denied"):
                await conn.scalar(text("SELECT app.share_prebuilt_dashboards()"))
    finally:
        await worker.dispose()


@pytest.mark.req("REQ-094")
async def test_req094_failing_share_does_not_fail_the_sign_in(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    owner = create_engine(prebuilt)
    with owner.begin() as c:
        c.execute(text("ALTER FUNCTION app.share_prebuilt_dashboards() RENAME TO share_broken"))
    sid = new_session_id()
    identity = Identity("share-m2", "Test User", "t@example.invalid", ("g-mgmt",))
    try:
        info = await create_login_session(engine, identity, hash_session_id(sid), 8)
    finally:
        with owner.begin() as c:
            c.execute(text("ALTER FUNCTION app.share_broken() RENAME TO share_prebuilt_dashboards"))
    assert info is not None
    assert await lookup_session(engine, hash_session_id(sid)) == info
    with owner.connect() as c:
        assert (
            c.scalar(
                text("SELECT count(*) FROM app.user_account WHERE entra_object_id = :o"),
                {"o": "share-m2"},
            )
            == 1
        )
    owner.dispose()
    assert _shares(prebuilt, "share-m2") == 0


OTHER = "ew-tec"
OTHER_SHARES = (
    "SELECT count(*) FROM app.dashboard_share s JOIN app.user_account u ON u.user_id = s.user_id"
    " JOIN app.dashboard d ON d.id = s.dashboard_id"
    " WHERE u.entra_object_id = :o AND d.tenant_id = :t"
)


def _shares_in(url: str, oid: str, tenant: str) -> int:
    owner = create_engine(url)
    with owner.connect() as c:
        count = c.scalar(text(OTHER_SHARES), {"o": oid, "t": tenant})
    owner.dispose()
    return int(count or 0)


async def _switch(eng: AsyncEngine, oid: str, groups: tuple[str, ...]) -> bool:
    old = hash_session_id(new_session_id())
    identity = Identity(oid, "Test User", "t@example.invalid", groups)
    assert await create_login_session(eng, identity, old, 8)
    return await switch_tenant(eng, old, hash_session_id(new_session_id()), OTHER) is not None


@pytest.mark.req("REQ-094")
@pytest.mark.req("REQ-051")
async def test_req094_switch_to_a_management_tenant_shares_its_dashboards_once(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    groups = ("g-mgmt", "g-share-mgmt-ew")
    assert await _switch(engine, "share-m3", groups)
    assert _shares_in(prebuilt, "share-m3", OTHER) == 1
    assert _shares_in(prebuilt, "share-m3", TENANT) == 2
    assert await _switch(engine, "share-m3", groups)
    assert _shares_in(prebuilt, "share-m3", OTHER) == 1


@pytest.mark.req("REQ-052")
async def test_req052_switch_without_management_in_the_target_shares_nothing(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    owner = create_engine(prebuilt)
    with owner.begin() as c:
        c.execute(
            text(
                "UPDATE app.tenant_group_map SET role = 'admin'"
                " WHERE group_object_id = 'g-share-mgmt-ew'"
            )
        )
    owner.dispose()
    assert await _switch(engine, "share-a4", ("g-share-admin", "g-share-mgmt-ew"))
    assert _shares_in(prebuilt, "share-a4", OTHER) == 0


@pytest.mark.req("REQ-051")
async def test_req051_switch_leaves_the_shares_of_the_source_tenant_unchanged(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    await _login(engine, "share-m4", "g-mgmt")
    before = _shares_in(prebuilt, "share-m4", TENANT)
    assert await _switch(engine, "share-m4", ("g-mgmt", "g-share-mgmt-ew"))
    assert _shares_in(prebuilt, "share-m4", TENANT) == before == 2


@pytest.mark.req("REQ-094")
async def test_req094_failing_share_does_not_fail_the_switch(
    engine: AsyncEngine,  # noqa: F811
    prebuilt: str,
) -> None:
    identity = Identity("share-m5", "Test User", "t@example.invalid", ("g-mgmt", "g-share-mgmt-ew"))
    old, new = hash_session_id(new_session_id()), hash_session_id(new_session_id())
    assert await create_login_session(engine, identity, old, 8)
    owner = create_engine(prebuilt)
    with owner.begin() as c:
        c.execute(text("ALTER FUNCTION app.share_prebuilt_dashboards() RENAME TO share_broken"))
    try:
        with capture_logs() as logs:
            info = await switch_tenant(engine, old, new, OTHER)
    finally:
        with owner.begin() as c:
            c.execute(text("ALTER FUNCTION app.share_broken() RENAME TO share_prebuilt_dashboards"))
    owner.dispose()
    assert info is not None
    assert await lookup_session(engine, new) == info
    failed = [e for e in logs if e["event"] == "prebuilt_share_failed"]
    assert len(failed) == 1
    assert set(failed[0]) == {"event", "log_level", "error_class"}
    assert failed[0]["error_class"] == "ProgrammingError"
    assert _shares_in(prebuilt, "share-m5", OTHER) == 0
