import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import BODY, CREDS, A, B, _app, _client, _stored

SYNC = "/api/admin/connectors/moco/sync"
JOBS = "SELECT tenant_id, lane, kind, dedupe_key FROM app.job WHERE kind LIKE 'sync.%'"


async def _save(client: httpx.AsyncClient) -> None:
    assert (await client.put(CREDS, json=BODY)).status_code == 204


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_sync_trigger_queues_one_backfill_on_the_low_lane(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await _save(client)
        first = await client.post(SYNC, json={})
        again = await client.post(SYNC, json={"kind": "backfill"})
    assert (first.status_code, first.json()) == (202, {"queued": True})
    assert (again.status_code, again.json()) == (202, {"queued": False})
    assert _stored(migrated_url, JOBS) == [(A, "low", "sync.backfill", "backfill:moco")]


@pytest.mark.integration
@pytest.mark.req("REQ-012")
async def test_req012_manual_incremental_uses_the_scheduler_job_on_the_high_lane(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await _save(client)
        response = await client.post(SYNC, json={"kind": "incremental"})
    assert response.status_code == 202
    assert _stored(migrated_url, JOBS) == [(A, "high", "sync.incremental", "incremental:moco")]


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_sync_trigger_needs_credentials_and_an_admin(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, B)) as client:
        assert (await client.post(SYNC, json={})).status_code == 409
        assert (await client.post(SYNC, json={"kind": "nightly"})).status_code == 422
    async with _client(_app(app_engine, A, roles=("management",))) as client:
        assert (await client.post(SYNC, json={})).status_code == 403
    assert _stored(migrated_url, JOBS) == []
