"""A reconcile run keeps the stored TeamOS sections (AIAD-425, REQ-057, REQ-030). Synthetic data."""

from collections.abc import Iterator
from typing import Any

import pytest
import respx
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.sync.backfill import run_backfill
from aiad.sync.reconcile import run_reconcile
from connectors.teamos.test_project_sections import (
    _heading,
    _item,
    _nested_router,
    _para,
    bid,
)
from connectors.teamos.test_teamos import (
    PROJECT_PROPS,
    PROJECTS_DB,
    in_db,
    page,
    router,  # noqa: F401
)
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import opened, role_url, worker_engine  # noqa: F401

TENANT = "code-invention"
TABLES = (
    "core.source_ref",
    "core.document",
    "core.project",
    "core.client",
    "raw.record",
    "app.sync_run",
    "app.sync_cursor",
    "app.connector",
)
COLUMNS = "SELECT overview, success_criteria, business_value FROM core.project WHERE tenant_id = :t"
VIEW = (
    "SELECT project_name, overview, success_criteria, business_value, team"
    " FROM curated.v_client_360_teamos WHERE tenant_id = :t"
)
PROPS = {**PROJECT_PROPS, "Client": {"type": "rich_text", "rich_text": [{"plain_text": "Acme"}]}}
TOP = [
    _heading("Project Overview"),
    _para("A synthetic overview."),
    _heading("Success Criteria"),
    _item(bid(1), "first", kids=True),
    _item(bid(2), "second"),
    _heading("Business Value"),
    _para("A synthetic reason."),
]
NESTED = {bid(1): [_item(bid(11), "nested one"), _item(bid(12), "nested two")]}


def _exec(url: str, sql: str, **params: Any) -> None:
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


def _rows(url: str, sql: str, as_app: bool = False) -> list[tuple[Any, ...]]:
    engine = create_engine(role_url(url, "aiad_app") if as_app else url)
    with engine.connect() as conn:
        # The app role reads the view under the row-level policy, so it needs the tenant.
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": TENANT})
        conn.execute(text("SELECT set_config('app.roles', 'management', true)"))
        rows = [tuple(r) for r in conn.execute(text(sql), {"t": TENANT})]
    engine.dispose()
    return rows


def _wipe(url: str) -> None:
    for table in TABLES:
        _exec(url, f"DELETE FROM {table} WHERE tenant_id = :t", t=TENANT)  # noqa: S608


@pytest.fixture(autouse=True)
def _clean(migrated_url: str) -> Iterator[None]:  # noqa: F811
    _wipe(migrated_url)
    yield
    _wipe(migrated_url)


@pytest.mark.integration
@pytest.mark.req("REQ-057")
@pytest.mark.req("REQ-030")
async def test_req057_a_reconcile_run_keeps_the_stored_sections_and_the_view_row(
    router: respx.MockRouter,  # noqa: F811
    worker_engine: AsyncEngine,  # noqa: F811
    migrated_url: str,  # noqa: F811
) -> None:
    conn, calls = _nested_router(router, TOP, NESTED, [page(1, in_db(PROJECTS_DB), PROPS)])
    _exec(
        migrated_url,
        "INSERT INTO app.connector (tenant_id, source) VALUES (:t, 'notion')",
        t=TENANT,
    )
    await run_backfill(worker_engine, TENANT, "notion", opened(conn))
    # The view lists a project under an AIAD client that is linked to the Notion client.
    _exec(
        migrated_url,
        "INSERT INTO core.client (id, tenant_id, source, source_id, name)"
        " VALUES (gen_random_uuid(), :t, 'aiad', 'acme', 'Acme');",
        t=TENANT,
    )
    _exec(
        migrated_url,
        "INSERT INTO core.source_ref (tenant_id, entity_type, entity_id, source, source_id)"
        " SELECT :t, 'client', a.id, 'notion', n.source_id FROM core.client a, core.client n"
        " WHERE a.tenant_id = :t AND a.source = 'aiad' AND n.tenant_id = :t"
        " AND n.source = 'notion'",
        t=TENANT,
    )
    columns, view = _rows(migrated_url, COLUMNS), _rows(migrated_url, VIEW, as_app=True)
    assert columns == [
        (
            "A synthetic overview.",
            "- first\n  - nested one\n  - nested two\n- second",
            "A synthetic reason.",
        )
    ]
    assert len(view) == 1 and view[0][1:4] == columns[0]

    reads = len(calls)
    await run_reconcile(worker_engine, TENANT, "notion", opened(conn), max_delete_percent=100)

    assert len(calls) == reads  # a reconcile makes no block read
    assert _rows(migrated_url, COLUMNS) == columns
    assert _rows(migrated_url, VIEW, as_app=True) == view
