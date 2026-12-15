from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.sync.http import SOURCE_HOSTS
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url


@pytest.fixture
async def app_engine(migrated_url: str, clean_rows: None) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


@pytest.fixture
def clean_rows(migrated_url: str) -> Iterator[None]:  # noqa: F811
    """Remove the rows the database tests leave; no other suite uses these rows."""
    yield
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.audit_event WHERE step_type = 'admin_change'"))
        # The seed state of the two tenants that are still onboarding (AIAD-211).
        conn.execute(
            text("DELETE FROM app.onboarding_checklist WHERE tenant_id <> 'code-invention'")
        )
        conn.execute(
            text("DELETE FROM app.tenant_group_map WHERE group_object_id LIKE 'synthetic-%'")
        )
        conn.execute(
            text("UPDATE app.tenant SET status = 'onboarding' WHERE tenant_id IN (:a, :b)"),
            {"a": "ew-tec", "b": "futurebrains"},
        )
        conn.execute(text("DELETE FROM app.connector_credential"))
        conn.execute(text("DELETE FROM app.sync_run WHERE tenant_id = 'ew-tec'"))
        # The unlinked TeamOS record of the reviewClients test (test_onboarding.py).
        conn.execute(
            text(
                "DELETE FROM core.client"
                " WHERE tenant_id = 'ew-tec' AND source = 'notion' AND source_id = 't-1'"
            )
        )
        conn.execute(text("DELETE FROM app.excluded_page"))
        conn.execute(text("DELETE FROM app.job WHERE kind LIKE 'sync.%'"))
        conn.execute(
            text("DELETE FROM app.connector WHERE source = ANY(:s)"), {"s": list(SOURCE_HOSTS)}
        )
        conn.execute(text("DELETE FROM app.source_budget WHERE source = 'synthetic'"))
    engine.dispose()
