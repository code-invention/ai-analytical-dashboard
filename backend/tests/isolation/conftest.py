import asyncio
import sys
from collections.abc import Callable, Coroutine, Iterator
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.synthetic.generator import seed_synthetic
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import base_tables, role_engine, role_url, tenants

USERS_PER_TENANT = 2


def run_async[T](factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
    """Run one coroutine; Windows needs the selector loop for psycopg async."""
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        return runner.run(factory())


def seed_tenant(admin_url: str, tenant: str) -> None:
    """Seed one tenant with the synthetic generator as aiad_worker, plus its app users."""
    url = role_url(admin_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD")

    async def seed() -> None:
        engine = create_async_engine(url, pool_size=1, max_overflow=0)
        try:
            await seed_synthetic(engine, tenant, 3, "small")
        finally:
            await engine.dispose()

    run_async(seed)
    owner = create_engine(admin_url)
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.job (tenant_id, lane, kind) VALUES (:t, 'high', 'isolation')"),
            {"t": tenant},
        )
        for n in range(USERS_PER_TENANT):
            conn.execute(
                text(
                    "INSERT INTO app.user_account"
                    " (tenant_id, entra_object_id, display_name, email, roles)"
                    " VALUES (:t, :o, 'Synthetic User', :e, ARRAY['management'])"
                ),
                {"t": tenant, "o": f"{tenant}-{n}", "e": f"user{n}@example.invalid"},
            )
    owner.dispose()


def purge(admin_url: str) -> None:
    """Remove everything the suite seeded; the superuser bypasses RLS."""
    owner = create_engine(admin_url)
    with owner.begin() as conn:
        listed = [t for t in base_tables(conn) if t.schema in ("raw", "core") and t.has_tenant_id]
        if listed:
            conn.execute(text("TRUNCATE " + ", ".join(t.qualified for t in listed)))
        conn.execute(text("DELETE FROM app.job"))
        conn.execute(text("DELETE FROM app.web_session"))
        conn.execute(text("DELETE FROM app.user_account"))
    owner.dispose()


def purge_tenant(admin_url: str, tenant: str) -> None:
    """Remove one tenant's rows; replica mode skips the foreign-key order."""
    owner = create_engine(admin_url)
    with owner.begin() as conn:
        conn.execute(text("SET LOCAL session_replication_role = replica"))
        for table in base_tables(conn):
            if table.schema in ("raw", "core", "app") and table.has_tenant_id:
                sql = f"DELETE FROM {table.qualified} WHERE tenant_id = :t"  # noqa: S608
                conn.execute(text(sql), {"t": tenant})
    owner.dispose()


@pytest.fixture(scope="module")
def admin_url(migrated_url: str) -> str:  # noqa: F811
    return migrated_url


@pytest.fixture(scope="module")
def seeded(admin_url: str) -> Iterator[list[str]]:
    """Seed every tenant in app.tenant (3 tenants + eval); remove the rows afterwards."""
    engine = create_engine(admin_url)
    with engine.connect() as conn:
        names = tenants(conn)
    engine.dispose()
    assert {"code-invention", "ew-tec", "futurebrains", "eval"} <= set(names)
    purge(admin_url)
    for tenant in names:
        seed_tenant(admin_url, tenant)
    yield names
    purge(admin_url)


@pytest.fixture(scope="module")
def owner_engine(admin_url: str) -> Iterator[Engine]:
    """Superuser engine: bypasses RLS, so it gives the expected own-row counts."""
    engine = create_engine(admin_url)
    yield engine
    engine.dispose()


@pytest.fixture
def engine_for(admin_url: str) -> Iterator[Callable[[str], Engine]]:
    """Role engines with one pooled connection each; closed after the test."""
    engines: list[Engine] = []

    def make(role: str) -> Engine:
        engines.append(role_engine(admin_url, role))
        return engines[-1]

    yield make
    for engine in engines:
        engine.dispose()
