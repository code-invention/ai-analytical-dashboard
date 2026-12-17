"""Asana sign-in through the API: the approved path to step 2, the test and the lists (AIAD-503).

The token endpoint is a fake (see test_oauth_routes) and Asana is a respx mock. The provider
entry is enabled by the test. All values are synthetic. This test needs the database.
"""

import json

import httpx
import pytest
import respx
import structlog
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY, A, _client, _stored
from admin.test_notion_oauth import ACCESS, CODE, REFRESH, web_session
from admin.test_oauth_routes import (
    ASANA_STORED,
    FakeAsana,
    _app,
    _callback,
    _enable,
    _settings,
    _start,
)
from aiad.sync.credentials import parse_key, unseal

__all__ = ["web_session"]  # the fixture of the Notion tests, used by name

BASE = "https://app.asana.com"


@pytest.mark.integration
@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-068")
@pytest.mark.req("REQ-070")
async def test_req099_an_approved_asana_sign_in_passes_the_test_and_lists_workspaces_untyped(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable(monkeypatch, "asana")
    app = _app(app_engine, _settings("asana"), FakeAsana())
    state = (await _start(app)).params["state"]
    with structlog.testing.capture_logs() as logs:
        callback = await _callback(app, code=CODE, state=state)
    assert callback.headers["location"] == "/admin/data-sources?connect=asana&step=2"
    [(kind, blob)] = _stored(migrated_url, ASANA_STORED)
    assert kind == "oauth"
    assert unseal(parse_key(KEY), A, "asana", bytes(blob))["access_token"] == ACCESS
    rows = {"data": [{"gid": "9001", "name": "Synthetic Space"}]}
    with respx.mock(base_url=BASE) as router:
        route = router.get(url__regex=r"/api/1\.0/(workspaces|projects|tasks)").mock(
            side_effect=lambda r: httpx.Response(200, json=rows)
        )
        async with _client(app) as client:
            tested = await client.post("/api/admin/connectors/asana/test")
            listed = await client.get("/api/admin/connectors/asana/workspaces")
    assert tested.json()["ok"] is True
    assert listed.json() == [{"id": "9001", "name": "Synthetic Space"}]
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {ACCESS}"}
    everything = callback.text + tested.text + listed.text + repr(logs) + json.dumps(tested.json())
    assert not any(secret in everything for secret in (CODE, ACCESS, REFRESH))
