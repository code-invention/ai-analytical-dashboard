"""The refresh lock is per tenant and source, for each provider (AIAD-491, REQ-097).

The token endpoints are fakes (httpx mock transport). The test values are plainly fake.
"""

import asyncio

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin import test_notion_oauth
from admin.test_credentials import KEY, A, _stored
from aiad.config import Settings
from aiad.sync.credentials import parse_key, seal, unseal
from aiad.sync.oauth_tokens import OAuthClient, refresh_stored_token

worker_engine = test_notion_oauth.worker_engine
ACCESS = "-".join(("test", "access", "1"))
REFRESH = "-".join(("test", "refresh", "1"))
ACCESS_2 = "-".join(("test", "access", "2"))
REFRESH_2 = "-".join(("test", "refresh", "2"))


def _settings() -> Settings:
    values: dict[str, object] = {
        "aiad_env": "dev",
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
        "credentials_encryption_key": SecretStr(KEY),
    }
    for source in ("notion", "asana"):
        values[f"{source}_oauth_client_id"] = "test-client-id"
        values[f"{source}_oauth_client_secret"] = SecretStr("-".join(("test", "client", "pw")))
        values[f"{source}_oauth_redirect_uri"] = "https://dev.example.test/callback"
    return Settings(**values)  # type: ignore[arg-type]


def _seed(migrated_url: str, source: str) -> None:
    blob = seal(parse_key(KEY), A, source, {"access_token": ACCESS, "refresh_token": REFRESH})
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, :s, :b, 'oauth')"
            ),
            {"t": A, "s": source, "b": blob},
        )
    engine.dispose()


def _current(migrated_url: str, source: str) -> dict[str, str]:
    sql = f"SELECT kind, ciphertext FROM app.connector_credential WHERE source = '{source}'"  # noqa: S608
    [(_, blob)] = _stored(migrated_url, sql)
    return unseal(parse_key(KEY), A, source, bytes(blob))


def _client(
    source: str,
    requests: list[httpx.Request],
    gate: asyncio.Event | None = None,
    started: asyncio.Event | None = None,
) -> OAuthClient:
    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if started is not None:
            started.set()
        if gate is not None:
            await gate.wait()
        # A provider that does not rotate (no new refresh token) keeps the stored one.
        return httpx.Response(200, json={"access_token": ACCESS_2})

    return OAuthClient(_settings(), source, httpx.MockTransport(handler))


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_two_parallel_refreshes_of_one_source_call_the_provider_once(
    worker_engine: AsyncEngine,
    migrated_url: str,
) -> None:
    _seed(migrated_url, "asana")
    requests: list[httpx.Request] = []
    client = _client("asana", requests)
    key = parse_key(KEY)
    results = await asyncio.gather(
        *(refresh_stored_token(worker_engine, key, client, A, ACCESS) for _ in range(2))
    )
    assert results == [ACCESS_2, ACCESS_2]
    assert len(requests) == 1
    stored = _current(migrated_url, "asana")
    assert (stored["access_token"], stored["refresh_token"]) == (ACCESS_2, REFRESH)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_refresh_of_another_source_does_not_wait_for_a_running_one(
    worker_engine: AsyncEngine,
    migrated_url: str,
) -> None:
    for source in ("notion", "asana"):
        _seed(migrated_url, source)
    key = parse_key(KEY)
    gate, started = asyncio.Event(), asyncio.Event()
    notion_requests: list[httpx.Request] = []
    asana_requests: list[httpx.Request] = []
    slow = asyncio.create_task(
        refresh_stored_token(
            worker_engine, key, _client("notion", notion_requests, gate, started), A, ACCESS
        )
    )
    await asyncio.wait_for(started.wait(), timeout=5)  # the first refresh holds its lock
    try:
        fast = refresh_stored_token(worker_engine, key, _client("asana", asana_requests), A, ACCESS)
        assert await asyncio.wait_for(fast, timeout=5) == ACCESS_2
    finally:
        gate.set()
    assert await slow == ACCESS_2
    assert len(asana_requests) == 1
