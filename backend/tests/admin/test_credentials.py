import base64
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import respx
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.sync.access_check import AccessCheck
from aiad.sync.contract import Connector
from aiad.sync.credentials import CredentialError, parse_key, seal, unseal
from aiad.sync.factories import ConnectorFactory, ConnectorSetup
from sync.fake import FakeConnector

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
KEY = base64.b64encode(bytes(range(32))).decode()
API_TOKEN = "synthetic-api-token-0001"  # noqa: S105
A, B = "code-invention", "ew-tec"
CREDS = "/api/admin/connectors/moco/credentials"
TEST = "/api/admin/connectors/moco/test"
OK = AccessCheck(True, None, None, ("users",))
BODY = {"baseUrl": "https://acme.mocoapp.com", "secret": API_TOKEN, "account": "svc-readonly"}


class _Factory:
    """Records every setup it receives and yields a stub connector."""

    def __init__(self, result: AccessCheck | Exception) -> None:
        self.result = result
        self.setups: list[ConnectorSetup] = []

    @asynccontextmanager
    async def __call__(self, setup: ConnectorSetup) -> AsyncIterator[Connector]:
        self.setups.append(setup)
        yield _Stub(self.result)


class _Stub(FakeConnector):
    def __init__(self, result: AccessCheck | Exception) -> None:
        super().__init__("moco")
        self._result = result

    async def check_access(self) -> AccessCheck:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _app(
    engine: AsyncEngine | None = None,
    tenant: str = A,
    roles: tuple[str, ...] = ("admin",),
    factories: Mapping[str, ConnectorFactory] | None = None,
) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
        credentials_encryption_key=SecretStr(KEY),
    )
    return create_app(settings, engine=engine, session_lookup=lookup, connector_factories=factories)


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


def _stored(migrated_url: str, sql: str) -> list[tuple[Any, ...]]:
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        rows = [tuple(r) for r in conn.execute(text(sql))]
    engine.dispose()
    return rows


# --- crypto, key format and guard: no database ---


@pytest.mark.req("REQ-070")
def test_req070_sealed_value_roundtrips_and_hides_the_secret() -> None:
    key = parse_key(KEY)
    blob = seal(key, A, "moco", {"secret": API_TOKEN})
    assert API_TOKEN.encode() not in blob
    assert unseal(key, A, "moco", blob) == {"secret": API_TOKEN}
    assert seal(key, A, "moco", {"secret": API_TOKEN}) != blob  # random nonce per value


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(("tenant", "source"), [(B, "moco"), (A, "jira")])
def test_req070_a_row_moved_to_another_tenant_or_source_does_not_decrypt(
    tenant: str, source: str
) -> None:
    blob = seal(parse_key(KEY), A, "moco", {"secret": API_TOKEN})
    with pytest.raises(CredentialError) as error:
        unseal(parse_key(KEY), tenant, source, blob)
    assert API_TOKEN not in str(error.value)


@pytest.mark.req("REQ-070")
def test_req070_tampered_or_foreign_key_ciphertext_is_rejected() -> None:
    blob = seal(parse_key(KEY), A, "moco", {"secret": API_TOKEN})
    with pytest.raises(CredentialError):
        unseal(parse_key(KEY), A, "moco", blob[:-1] + bytes([blob[-1] ^ 1]))
    other = base64.b64encode(bytes(range(1, 33))).decode()
    with pytest.raises(CredentialError):
        unseal(parse_key(other), A, "moco", blob)


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(
    "bad",
    [
        base64.b64encode(bytes(31)).decode(),
        base64.b64encode(bytes(33)).decode(),
        KEY.rstrip("="),
        "not base64 !!" + KEY[:31],
        "",
    ],
)
def test_req070_key_must_be_32_bytes_of_padded_base64(bad: str) -> None:
    with pytest.raises(ValueError, match="CREDENTIALS_ENCRYPTION_KEY"):
        parse_key(bad)


@pytest.mark.req("REQ-070")
def test_req070_settings_refuse_to_start_on_a_bad_or_missing_key() -> None:
    with pytest.raises(ValueError, match="CREDENTIALS_ENCRYPTION_KEY"):
        Settings(aiad_env="dev", credentials_encryption_key=SecretStr("c2hvcnQ="))
    production = Settings(
        aiad_env="production",
        aiad_app_db_password=SecretStr("pw"),  # noqa: S106
        session_secret=SecretStr("s"),  # noqa: S106
    )
    with pytest.raises(ValueError, match="CREDENTIALS_ENCRYPTION_KEY must be set"):
        create_app(production)


@pytest.mark.req("REQ-002")
async def test_req002_only_admin_reaches_the_credential_routes() -> None:
    async with _client(_app(roles=("management",))) as client:
        assert (await client.put(CREDS, json=BODY)).status_code == 403
        assert (await client.post(TEST)).status_code == 403
        assert (await client.get("/api/admin/connectors")).status_code == 403


# --- API with a database ---


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_tenant_b_admin_sees_none_of_tenant_a_credentials(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(CREDS, json=BODY)).status_code == 204
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
        assert listed["moco"]["hasCredentials"] is True
    async with _client(_app(app_engine, B, factories={"moco": _Factory(OK)})) as client:
        listed = (await client.get("/api/admin/connectors")).json()
        assert [c["hasCredentials"] for c in listed] == [False] * len(listed)
        assert (await client.post(TEST)).status_code == 409


@pytest.mark.integration
@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-070")
async def test_req070_no_response_and_no_stored_column_holds_the_secret(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        put = await client.put(CREDS, json=BODY)
        listing = await client.get("/api/admin/connectors")
    assert put.status_code == 204
    for body in (put.text, listing.text):
        assert API_TOKEN not in body
        assert "ciphertext" not in body
    [(blob,)] = _stored(migrated_url, "SELECT ciphertext FROM app.connector_credential")
    [(config,)] = _stored(migrated_url, "SELECT config::text FROM app.connector")
    assert API_TOKEN.encode() not in bytes(blob)
    assert unseal(parse_key(KEY), A, "moco", bytes(blob))["secret"] == API_TOKEN
    assert API_TOKEN not in str(config)
    assert "https://acme.mocoapp.com" in str(config)


@pytest.mark.integration
@pytest.mark.req("REQ-002")
@pytest.mark.parametrize(
    "url", ["http://acme.mocoapp.com", "https://evil.example", "https://127.0.0.1", None]
)
async def test_req002_a_base_url_outside_the_allow_list_is_rejected_and_nothing_is_stored(
    app_engine: AsyncEngine, migrated_url: str, url: str | None
) -> None:
    async with _client(_app(app_engine)) as client:
        response = await client.put(CREDS, json={**BODY, "baseUrl": url})
    assert response.status_code == 422
    assert API_TOKEN not in response.text
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'moco'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_unknown_source_is_404_and_fixed_host_sources_ignore_the_base_url(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        assert (
            await client.put("/api/admin/connectors/nope/credentials", json=BODY)
        ).status_code == 404
        body = {"secret": API_TOKEN, "baseUrl": "https://evil.example"}
        put = await client.put("/api/admin/connectors/teamos/credentials", json=body)
    assert put.status_code == 204
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'notion'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_a_second_save_replaces_the_secret(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        await client.put(CREDS, json=BODY)
        again = await client.put(CREDS, json={**BODY, "secret": "synthetic-two"})
    assert again.status_code == 204
    rows = _stored(migrated_url, "SELECT ciphertext FROM app.connector_credential")
    assert len(rows) == 1
    assert unseal(parse_key(KEY), A, "moco", bytes(rows[0][0]))["secret"] == "synthetic-two"  # noqa: S105


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_test_connection_reports_success_and_shares_one_budget(
    app_engine: AsyncEngine,
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        await client.put(CREDS, json=BODY)
        first = await client.post(TEST)
        await client.post(TEST)
    assert first.json()["ok"] is True
    assert first.json()["message"] == "MOCO accepted the key. AIAD can read users."
    assert factory.setups[0].credentials == {"secret": API_TOKEN, "account": "svc-readonly"}
    assert factory.setups[0].base_url == "https://acme.mocoapp.com"
    assert factory.setups[0].budget is factory.setups[1].budget


@pytest.mark.integration
@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(
    "result",
    [
        AccessCheck(False, "access_rejected", None, ()),
        RuntimeError(f"401 for token {API_TOKEN}"),
        httpx.ConnectError(API_TOKEN),
    ],
)
async def test_req070_a_failing_test_connection_shows_a_clear_error_without_the_secret(
    app_engine: AsyncEngine, result: AccessCheck | Exception, capfd: pytest.CaptureFixture[str]
) -> None:
    async with _client(_app(app_engine, factories={"moco": _Factory(result)})) as client:
        await client.put(CREDS, json=BODY)
        response = await client.post(TEST)
    captured = capfd.readouterr()
    assert API_TOKEN not in captured.out + captured.err
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["message"]
    assert API_TOKEN not in response.text


@pytest.mark.integration
@pytest.mark.req("REQ-011")
async def test_req011_rate_limiting_means_retry_later_not_a_failure(
    app_engine: AsyncEngine,
) -> None:
    factory = _Factory(AccessCheck(False, "rate_limited", None, ()))
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        await client.put(CREDS, json=BODY)
        body = (await client.post(TEST)).json()
    assert body["failureClass"] == "rate_limited"
    assert body["ok"] is False


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_test_without_credentials_is_409_and_without_a_connector_501(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, factories={"moco": _Factory(OK)})) as client:
        assert (await client.post(TEST)).status_code == 409
    async with _client(_app(app_engine, factories={})) as client:
        assert (await client.post(TEST)).status_code == 501


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_app_without_factory_argument_has_the_source_factories(
    app_engine: AsyncEngine,
) -> None:
    # As the container starts it: create_app() gets no factories, so test-connection is not 501.
    async with _client(_app(app_engine)) as client:
        assert (await client.post(TEST)).status_code == 409


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_only_admin_role_reads_or_writes_credential_rows(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine)) as client:
        await client.put(CREDS, json=BODY)
    # RLS, below the route guard: a Management session of the same tenant sees no row.
    from aiad.tenancy.context import TenantContext, tenant_session

    async with tenant_session(app_engine, TenantContext(A, "u-2", ("management",))) as session:
        seen = (
            await session.execute(text("SELECT count(*) FROM app.connector_credential"))
        ).scalar_one()
    assert seen == 0


@pytest.mark.req("REQ-070")
def test_req070_a_bad_key_error_shows_neither_the_key_nor_other_secrets() -> None:
    bad_key, session = "synthetic-bad-key-value", "synthetic-session-secret-value"
    with pytest.raises(ValueError, match="CREDENTIALS_ENCRYPTION_KEY") as error:
        Settings.model_validate(
            {
                "aiad_env": "dev",
                "credentials_encryption_key": bad_key,
                "session_secret": session,
            }
        )
    assert bad_key not in str(error.value)
    assert session not in str(error.value)


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_the_api_says_teamos_and_stores_notion(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"notion": factory})) as client:
        put = await client.put(
            "/api/admin/connectors/teamos/credentials", json={"secret": API_TOKEN}
        )
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
        tested = await client.post("/api/admin/connectors/teamos/test")
        assert (
            await client.put("/api/admin/connectors/notion/credentials", json=BODY)
        ).status_code == 404
        assert (await client.post("/api/admin/connectors/notion/test")).status_code == 404
    assert put.status_code == 204
    assert listed["teamos"]["hasCredentials"] is True
    assert "notion" not in listed
    assert tested.json()["ok"] is True
    assert factory.setups[0].source == "notion"
    assert _stored(migrated_url, "SELECT source FROM app.connector_credential") == [("notion",)]


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_teamos_test_connection_with_default_factories_is_ok(
    app_engine: AsyncEngine,
) -> None:
    with respx.mock(assert_all_called=False) as router:
        router.post("https://api.notion.com/v1/search").respond(200, json={"results": []})
        async with _client(_app(app_engine)) as client:
            saved = await client.put(
                "/api/admin/connectors/teamos/credentials", json={"secret": API_TOKEN}
            )
            body = (await client.post("/api/admin/connectors/teamos/test")).json()
    assert saved.status_code == 204
    assert body["ok"] is True
