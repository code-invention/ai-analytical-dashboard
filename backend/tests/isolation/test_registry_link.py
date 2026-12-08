# ruff: noqa: F811
"""An Admin cannot link records across tenants (REQ-017, tenant isolation), synthetic data."""

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_links import (  # noqa: F401
    CLIENT,
    A,
    B,
    _app,
    _client,
    _company,
    _registry,
    _sql,
    app_engine,
    clean_rows,
)
from db.conftest import migrated_url  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-017")]

BODY = {"source": "hubspot", "sourceId": "h1"}


async def test_req017_an_admin_cannot_link_a_record_of_another_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Own Client", A)
    _company(migrated_url, "h1", "Other Tenant Company", B)
    async with _client(_app(app_engine, A)) as client:
        response = await client.post(f"/api/admin/registry/clients/{CLIENT}/links", json=BODY)

    assert response.status_code == 404
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(0,)]


async def test_req017_an_admin_cannot_link_to_a_registry_record_of_another_tenant(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", CLIENT, "Other Tenant Client", B)
    _company(migrated_url, "h1", "Own Company", A)
    async with _client(_app(app_engine, A)) as client:
        response = await client.post(f"/api/admin/registry/clients/{CLIENT}/links", json=BODY)

    assert response.status_code == 404
    assert _sql(migrated_url, "SELECT count(*) FROM core.source_ref") == [(0,)]
