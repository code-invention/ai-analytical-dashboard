"""A tenant connects its sources with no setup checklist (REQ-085, changed 2026-12-16).

Tenant B (ew-tec) has no stored access, no mapped Entra group and the seed value `onboarding`
in `app.tenant.status`. No route reads that column. All data is synthetic.
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials
from admin.test_credentials import API_TOKEN, OK, B, _app, _client, _Factory, _stored

URL = "/api/admin/onboarding-checklist"
MOCO = "/api/admin/connectors/moco"
CONNECT = {"baseUrl": "acme.mocoapp.com", "secret": API_TOKEN}
CREDENTIALS = "SELECT tenant_id FROM app.connector_credential"
STATUS = "SELECT status FROM app.tenant WHERE tenant_id = 'ew-tec'"


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-089")
async def test_req085_a_tenant_with_no_setup_connects_a_source(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, B, factories={"moco": factory})) as client:
        response = await client.post(f"{MOCO}/connect", json=CONNECT)
    assert response.status_code == 200
    assert "openItems" not in response.text
    assert len(factory.setups) == 1  # the access is tested once, then stored
    assert _stored(migrated_url, CREDENTIALS) == [(B,)]
    # The connection changes no tenant status: the column is not read any more.
    assert _stored(migrated_url, STATUS) == [("onboarding",)]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
@pytest.mark.req("REQ-095")
async def test_req085_enable_pause_and_resume_need_no_setup(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await seed_credentials(app_engine, B, "moco", {"secret": API_TOKEN}, "https://acme.mocoapp.com")
    async with _client(_app(app_engine, B)) as client:
        enabled = await client.put(MOCO, json={"enabled": True})
        paused = await client.post(f"{MOCO}/pause")
        resumed = await client.post(f"{MOCO}/resume")
    assert enabled.status_code == 200
    assert paused.status_code == 204
    assert resumed.status_code == 204
    assert _stored(
        migrated_url, "SELECT enabled FROM app.connector WHERE tenant_id = 'ew-tec'"
    ) == [(True,)]


@pytest.mark.integration
@pytest.mark.req("REQ-085")
async def test_req085_the_checklist_api_is_gone(app_engine: AsyncEngine) -> None:
    async with _client(_app(app_engine, B)) as client:
        read = await client.get(URL)
        write = await client.put(URL, json={})
    assert read.status_code == 404
    assert write.status_code == 404
