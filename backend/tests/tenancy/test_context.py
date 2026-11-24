from collections.abc import Awaitable, Callable

import httpx
import pytest
from fastapi import FastAPI, Request, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.tenancy.context import MissingTenantContextError, TenantContext, tenant_session
from aiad.tenancy.deps import TenantSession
from aiad.tenancy.worker import create_worker_engine, run_job

COUNT = text("SELECT count(*) FROM app.tenancy_probe")
SETTINGS = text(
    "SELECT current_setting('app.tenant_id', true), current_setting('app.user_id', true),"
    " current_setting('app.roles', true)"
)
CTX_A = TenantContext("tenant-a", "user-1", ("management", "admin"))
integration = pytest.mark.integration


@integration
@pytest.mark.req("REQ-066")
async def test_req066_context_is_set_inside_the_transaction(app_engine: AsyncEngine) -> None:
    async with tenant_session(app_engine, CTX_A) as session:
        row = (await session.execute(SETTINGS)).one()
        count = (await session.execute(COUNT)).scalar_one()
    assert tuple(row) == ("tenant-a", "user-1", "management,admin")
    assert count == 1


@integration
@pytest.mark.req("REQ-066")
async def test_req066_pooled_connection_keeps_no_context_after_the_transaction(
    app_engine: AsyncEngine,
) -> None:
    async with tenant_session(app_engine, CTX_A):
        pass
    # pool_size=1, max_overflow=0: this session reuses the same connection.
    async with AsyncSession(app_engine) as session, session.begin():
        assert (await session.execute(COUNT)).scalar_one() == 0
        assert tuple((await session.execute(SETTINGS)).one()) == ("", "", "")


@integration
@pytest.mark.req("REQ-066")
async def test_req066_context_is_cleared_after_a_failed_transaction(
    app_engine: AsyncEngine,
) -> None:
    with pytest.raises(RuntimeError, match="boom"):
        async with tenant_session(app_engine, CTX_A):
            raise RuntimeError("boom")
    async with AsyncSession(app_engine) as session, session.begin():
        assert (await session.execute(COUNT)).scalar_one() == 0


@integration
@pytest.mark.req("REQ-066")
async def test_req066_missing_context_raises_before_any_sql(app_engine: AsyncEngine) -> None:
    with pytest.raises(MissingTenantContextError):
        async with tenant_session(app_engine, None):
            pytest.fail("session must not open")
    assert app_engine.pool.checkedout() == 0  # type: ignore[attr-defined]
    assert app_engine.pool.checkedin() == 0  # type: ignore[attr-defined]


@pytest.mark.req("REQ-066")
@pytest.mark.parametrize(
    ("tenant_id", "user_id", "roles"),
    [("", "u", ()), ("t", "", ()), ("t", "u", ("a,b",)), ("t", "u", ("",))],
)
def test_req066_invalid_context_is_rejected(
    tenant_id: str, user_id: str, roles: tuple[str, ...]
) -> None:
    with pytest.raises(MissingTenantContextError):
        TenantContext(tenant_id, user_id, roles)


@integration
@pytest.mark.req("REQ-066")
async def test_req066_values_are_bound_parameters_not_sql(app_engine: AsyncEngine) -> None:
    hostile = TenantContext("x'); DROP TABLE app.tenancy_probe; --", "u", ("r",))
    async with tenant_session(app_engine, hostile) as session:
        assert (await session.execute(COUNT)).scalar_one() == 0
    async with tenant_session(app_engine, CTX_A) as session:
        assert (await session.execute(COUNT)).scalar_one() == 1


@integration
@pytest.mark.req("REQ-066")
async def test_req066_worker_job_runs_with_job_tenant_and_worker_role(
    worker_engine: AsyncEngine,
) -> None:
    async def job(session: AsyncSession) -> tuple[str, int]:
        roles = (await session.execute(text("SELECT current_setting('app.roles', true)"))).scalar()
        return str(roles), (await session.execute(COUNT)).scalar_one()

    assert await run_job(worker_engine, "tenant-b", job) == ("worker", 1)
    with pytest.raises(MissingTenantContextError):
        await run_job(worker_engine, "", job)


@integration
@pytest.mark.req("REQ-066")
async def test_req066_api_dependency_sets_context_and_rejects_missing_context(
    app_engine: AsyncEngine,
) -> None:
    app = FastAPI()
    app.state.engine = app_engine

    @app.middleware("http")
    async def fake_auth(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if tenant := request.headers.get("x-tenant"):
            request.state.tenant_context = TenantContext(tenant, "u", ())
        return await call_next(request)

    @app.get("/rows")
    async def rows(session: TenantSession) -> dict[str, int]:
        return {"n": (await session.execute(COUNT)).scalar_one()}

    @app.post("/dup")
    async def dup(session: TenantSession) -> dict[str, str]:
        insert = text("INSERT INTO app.tenancy_deferred VALUES ('tenant-b')")
        await session.execute(insert)
        await session.execute(insert)  # the unique violation surfaces at COMMIT
        return {"status": "ok"}

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        ok = await client.get("/rows", headers={"x-tenant": "tenant-b"})
        missing = await client.get("/rows")
        failed_commit = await client.post("/dup", headers={"x-tenant": "tenant-b"})
    assert ok.json() == {"n": 1}
    # Only "the request fails": AIAD-122 maps a missing context to 401.
    assert missing.status_code >= 400
    # A failed COMMIT must not return 2xx.
    assert failed_commit.status_code >= 500


@pytest.mark.req("REQ-066")
async def test_req066_worker_engine_uses_worker_role_and_pool_size() -> None:
    settings = Settings.model_validate(
        {
            "aiad_env": "production",
            "aiad_app_db_password": "a",
            "aiad_worker_db_password": "w",
            "session_secret": "s",
            "database_pool_size": 3,
        }
    )
    engine = create_worker_engine(settings)
    try:
        assert engine.url.username == "aiad_worker"
        assert engine.pool.size() == 3  # type: ignore[attr-defined]
    finally:
        await engine.dispose()


@pytest.mark.req("REQ-066")
def test_req066_worker_url_needs_a_password_outside_dev() -> None:
    settings = Settings.model_validate(
        {"aiad_env": "staging", "aiad_app_db_password": "a", "session_secret": "s"}
    )
    with pytest.raises(ValueError, match="AIAD_WORKER_DB_PASSWORD"):
        settings.worker_database_url()
