from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from db.conftest import ROLE_PASSWORD_ENV, migrated_url, owner_url  # noqa: F401

TABLE = "app.tenancy_probe"
DEFERRED = "app.tenancy_deferred"


def _role_url(base_url: str, role: str, password: str) -> str:
    url = make_url(base_url).set(username=role, password=password)
    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


@pytest.fixture(scope="module")
def probe_table(owner_url: str, migrated_url: str) -> Iterator[str]:  # noqa: F811
    """Temporary RLS table shaped like the architecture policy; the owner creates and drops it."""
    engine = create_engine(owner_url)
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {TABLE}"))
        conn.execute(text(f"CREATE TABLE {TABLE} (tenant_id text NOT NULL, note text NOT NULL)"))
        conn.execute(text(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY"))
        conn.execute(text(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY"))
        conn.execute(
            text(
                f"CREATE POLICY tenant ON {TABLE} USING"
                " (tenant_id = current_setting('app.tenant_id', true))"
                " WITH CHECK (tenant_id = current_setting('app.tenant_id', true))"
            )
        )
        conn.execute(text(f"GRANT SELECT, INSERT ON {TABLE} TO aiad_app, aiad_worker"))
        conn.execute(text(f"INSERT INTO {TABLE} VALUES ('tenant-a', 'a1'), ('tenant-b', 'b1')"))  # noqa: S608
        # A deferred unique constraint fails at COMMIT, not at INSERT.
        conn.execute(text(f"DROP TABLE IF EXISTS {DEFERRED}"))
        conn.execute(
            text(
                f"CREATE TABLE {DEFERRED} "
                "(tenant_id text NOT NULL UNIQUE DEFERRABLE INITIALLY DEFERRED)"
            )
        )
        conn.execute(text(f"ALTER TABLE {DEFERRED} ENABLE ROW LEVEL SECURITY"))
        conn.execute(text(f"ALTER TABLE {DEFERRED} FORCE ROW LEVEL SECURITY"))
        conn.execute(
            text(
                f"CREATE POLICY tenant ON {DEFERRED} USING"
                " (tenant_id = current_setting('app.tenant_id', true))"
                " WITH CHECK (tenant_id = current_setting('app.tenant_id', true))"
            )
        )
        conn.execute(text(f"GRANT SELECT, INSERT ON {DEFERRED} TO aiad_app"))
    yield TABLE
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE {TABLE}"))
        conn.execute(text(f"DROP TABLE {DEFERRED}"))
    engine.dispose()


@pytest.fixture
async def app_engine(migrated_url: str, probe_table: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    """aiad_app engine with one pooled connection, so every session reuses it."""
    url = _role_url(migrated_url, "aiad_app", ROLE_PASSWORD_ENV["AIAD_APP_DB_PASSWORD"])
    engine = create_async_engine(url, pool_size=1, max_overflow=0)
    yield engine
    await engine.dispose()


@pytest.fixture
async def worker_engine(migrated_url: str, probe_table: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    url = _role_url(migrated_url, "aiad_worker", ROLE_PASSWORD_ENV["AIAD_WORKER_DB_PASSWORD"])
    engine = create_async_engine(url, pool_size=1, max_overflow=0)
    yield engine
    await engine.dispose()
