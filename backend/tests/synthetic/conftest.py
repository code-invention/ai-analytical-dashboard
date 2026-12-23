from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from db.conftest import ROLE_PASSWORD_ENV, migrated_url, owner_url  # noqa: F401
from fixtures.synthetic import synthetic_rows  # noqa: F401

TENANTS = ("synthetic-a", "synthetic-b", "synthetic-c")


@pytest.fixture(scope="module")
def tenants(migrated_url: str) -> Iterator[tuple[str, ...]]:  # noqa: F811
    """Tenant rows for the seed target; the seeded rows are removed afterwards."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for tenant in TENANTS:
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', true) ON CONFLICT DO NOTHING"
                ),
                {"t": tenant},
            )
    yield TENANTS
    with engine.begin() as conn:
        for table in (
            "raw.record",
            "core.work_item_project",
            "core.work_item",
            "core.document_chunk",
            "core.document",
            "core.issue_status_change",
            "core.issue",
            "core.sprint",
            "core.deal",
            "core.company",
            "core.invoice",
            "core.time_entry",
            "core.absence",
            "core.employment_contract",
            "core.team_member",
            "core.team",
            "core.person_identity",
            "core.person",
            "core.task",
            "core.project",
            "core.client",
        ):
            conn.execute(text(f"DELETE FROM {table} WHERE tenant_id LIKE 'synthetic-%'"))  # noqa: S608
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'synthetic-%'"))
    engine.dispose()


@pytest.fixture
async def worker_engine(
    migrated_url: str,  # noqa: F811
    tenants: tuple[str, ...],
) -> AsyncIterator[AsyncEngine]:
    url = (
        make_url(migrated_url)
        .set(
            username="aiad_worker",
            password=ROLE_PASSWORD_ENV["AIAD_WORKER_DB_PASSWORD"],
            drivername="postgresql+psycopg",
        )
        .render_as_string(hide_password=False)
    )
    engine = create_async_engine(url, pool_size=1, max_overflow=0)
    yield engine
    await engine.dispose()
