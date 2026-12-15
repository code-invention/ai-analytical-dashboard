"""POST /api/webhooks/{source}/{tenantKey} (AIAD-200, REQ-014, REQ-015): signed synthetic requests,
a frozen clock, a real database. Test secrets are generated at run time."""

import base64
import hashlib
import hmac
import json
import secrets
from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import structlog
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.config import Settings
from aiad.main import create_app
from aiad.sync.credentials import seal
from db.conftest import migrated_url, owner_url  # noqa: F401  (database fixtures)
from isolation.support import role_url

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
TENANT = "code-invention"
PUBLIC = "https://dash.example.test"
FIXED_BODY = {"error": "unauthorized"}
JOBS = "SELECT dedupe_key, lane, payload FROM app.job WHERE kind = 'webhook.fetch' ORDER BY 1"
DELIVERIES = "SELECT count(*) FROM app.webhook_delivery"


def _millis(moment: datetime) -> int:
    return int(moment.timestamp() * 1000)


class Env:
    def __init__(self, url: str) -> None:
        self.url = url
        self.enc_key = secrets.token_bytes(32)
        self.secret = secrets.token_hex(16)
        self.now = NOW
        self.engine = create_engine(url)
        with self.engine.connect() as conn:
            self.tenant_key = conn.execute(
                text("SELECT webhook_key FROM app.tenant WHERE tenant_id = :t"), {"t": TENANT}
            ).scalar_one()

    def store_secret(self, source: str, value: str | None = None) -> None:
        blob = seal(self.enc_key, TENANT, f"webhook:{source}", {"secret": value or self.secret})
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO app.webhook_secret (tenant_id, source, ciphertext)"
                    " VALUES (:t, :s, :c) ON CONFLICT (tenant_id, source)"
                    " DO UPDATE SET ciphertext = excluded.ciphertext"
                ),
                {"t": TENANT, "s": source, "c": blob},
            )

    def rows(self, sql: str) -> list[Any]:
        with self.engine.connect() as conn:
            return list(conn.execute(text(sql)).mappings())

    def clean(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text("DELETE FROM app.job WHERE kind = 'webhook.fetch'"))
            conn.execute(text("DELETE FROM app.webhook_delivery"))
            conn.execute(text("DELETE FROM app.webhook_secret"))

    def path(self, source: str, key: str | None = None) -> str:
        return f"/api/webhooks/{source}/{key or self.tenant_key}"

    def jira(
        self, payload: Any, *, secret: str | None = None, overrides: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        body = json.dumps(payload, separators=(",", ":")).encode()
        mac = hmac.new((secret or self.secret).encode(), body, hashlib.sha256).hexdigest()
        headers = {"X-Hub-Signature": f"sha256={mac}", "Content-Type": "application/json"}
        return {"content": body, "headers": {**headers, **(overrides or {})}}

    def hubspot(
        self, payload: Any, *, sent: datetime | None = None, secret: str | None = None
    ) -> dict[str, Any]:
        body = json.dumps(payload, separators=(",", ":")).encode()
        stamp = str(_millis(sent or self.now))
        uri = PUBLIC + self.path("hubspot")
        message = b"POST" + uri.encode() + body + stamp.encode()
        mac = hmac.new((secret or self.secret).encode(), message, hashlib.sha256).digest()
        headers = {
            "X-HubSpot-Signature-v3": base64.b64encode(mac).decode(),
            "X-HubSpot-Request-Timestamp": stamp,
            "Content-Type": "application/json",
        }
        return {"content": body, "headers": headers}


@pytest.fixture
def env(migrated_url: str) -> Iterator[Env]:  # noqa: F811
    state = Env(migrated_url)
    state.clean()
    state.store_secret("jira")
    state.store_secret("hubspot")
    yield state
    state.clean()
    state.engine.dispose()


def _settings(env: Env, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "aiad_env": "staging",
        "aiad_app_db_password": SecretStr("test-only"),
        "webhooks_enabled": True,
        "aiad_public_url": PUBLIC,
        "credentials_encryption_key": SecretStr(base64.b64encode(env.enc_key).decode()),
        "session_secret": SecretStr("test-only-session-secret"),
        "entra_redirect_uri": "http://test/api/auth/callback",
    }
    return Settings(**(values | overrides))


@pytest.fixture
async def http(env: Env) -> AsyncIterator[Callable[..., httpx.AsyncClient]]:
    engines = []

    def make(**settings: Any) -> httpx.AsyncClient:
        engine = create_async_engine(role_url(env.url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
        engines.append(engine)
        app = create_app(_settings(env, **settings), engine=engine, clock=lambda: env.now)
        # A different Host header must not matter: HubSpot signs the configured public URL.
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://other-host.invalid"
        )

    yield make
    for engine in engines:
        await engine.dispose()


JIRA_EVENT = {
    "timestamp": _millis(NOW),
    "webhookEvent": "jira:issue_updated",
    "issue": {"id": "10001"},
}
HUBSPOT_EVENT = [{"eventId": 1, "subscriptionType": "deal.propertyChange", "objectId": 555}]


@pytest.mark.req("REQ-014")
async def test_req014_dev_keeps_the_path_closed_with_a_404(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    async with http(webhooks_enabled=False) as client:
        response = await client.post(env.path("jira"), **env.jira(JIRA_EVENT))

    assert response.status_code == 404
    assert env.rows(JOBS) == []


@pytest.mark.req("REQ-014")
async def test_req014_a_valid_jira_request_queues_one_high_lane_fetch_job(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    async with http() as client:
        response = await client.post(env.path("jira"), **env.jira(JIRA_EVENT))

    assert response.status_code == 200
    (job,) = env.rows(JOBS)
    assert job["dedupe_key"] == "webhook.fetch:jira:issue:10001"
    assert job["lane"] == "high"
    assert job["payload"] == {"source": "jira", "entity": "issue", "record_id": "10001"}


@pytest.mark.req("REQ-014")
async def test_req014_a_valid_hubspot_v3_request_queues_a_job_and_ignores_the_host_header(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    async with http() as client:
        response = await client.post(env.path("hubspot"), **env.hubspot(HUBSPOT_EVENT))

    assert response.status_code == 200
    assert [r["dedupe_key"] for r in env.rows(JOBS)] == ["webhook.fetch:hubspot:deal:555"]


def _bad_requests(env: Env) -> dict[str, tuple[str, dict[str, Any]]]:
    good = env.jira(JIRA_EVENT)
    other = secrets.token_hex(16)
    old = {**JIRA_EVENT, "timestamp": _millis(NOW - timedelta(minutes=6))}
    future = {**JIRA_EVENT, "timestamp": _millis(NOW + timedelta(minutes=2))}
    no_stamp = {k: v for k, v in JIRA_EVENT.items() if k != "timestamp"}
    unknown_key = "0" * 32
    return {
        "wrong signature": (env.path("jira"), env.jira(JIRA_EVENT, secret=other)),
        "missing header": (
            env.path("jira"),
            {"content": good["content"], "headers": {"Content-Type": "application/json"}},
        ),
        "malformed header": (
            env.path("jira"),
            env.jira(JIRA_EVENT, overrides={"X-Hub-Signature": "sha256=é".encode("latin-1")}),
        ),
        "unknown tenant key": (env.path("jira", unknown_key), good),
        "malformed tenant key": (env.path("jira", "tenant"), good),
        "unknown source": (env.path("notion"), good),
        "old timestamp": (env.path("jira"), env.jira(old)),
        "future timestamp": (env.path("jira"), env.jira(future)),
        "missing timestamp": (env.path("jira"), env.jira(no_stamp)),
        "body changed after signing": (
            env.path("jira"),
            {"content": good["content"] + b" ", "headers": good["headers"]},
        ),
        "hubspot old timestamp": (
            env.path("hubspot"),
            env.hubspot(HUBSPOT_EVENT, sent=NOW - timedelta(minutes=6)),
        ),
        "hubspot wrong secret": (env.path("hubspot"), env.hubspot(HUBSPOT_EVENT, secret=other)),
    }


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize(
    "case",
    [
        "wrong signature", "missing header", "malformed header", "unknown tenant key",
        "malformed tenant key", "unknown source", "old timestamp", "future timestamp",
        "missing timestamp", "body changed after signing", "hubspot old timestamp",
        "hubspot wrong secret",
    ],
)  # fmt: skip
async def test_req014_every_verification_failure_is_the_same_401_and_creates_nothing(
    case: str, env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    path, request = _bad_requests(env)[case]
    async with http() as client:
        response = await client.post(path, **request)

    assert response.status_code == 401
    assert response.json() == FIXED_BODY
    assert env.rows(JOBS) == []
    assert env.rows(DELIVERIES)[0]["count"] == 0


@pytest.mark.req("REQ-014")
async def test_req014_a_tenant_without_a_stored_secret_is_the_same_401(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    with env.engine.begin() as conn:
        conn.execute(text("DELETE FROM app.webhook_secret WHERE source = 'jira'"))
    async with http() as client:
        response = await client.post(env.path("jira"), **env.jira(JIRA_EVENT))

    assert (response.status_code, response.json()) == (401, FIXED_BODY)
    assert env.rows(JOBS) == []


@pytest.mark.req("REQ-014")
async def test_req014_a_secret_sealed_for_another_tenant_does_not_open(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    blob = seal(env.enc_key, "ew-tec", "webhook:jira", {"secret": env.secret})
    with env.engine.begin() as conn:
        conn.execute(
            text("UPDATE app.webhook_secret SET ciphertext = :c WHERE source = 'jira'"), {"c": blob}
        )
    async with http() as client:
        response = await client.post(env.path("jira"), **env.jira(JIRA_EVENT))

    assert response.status_code == 401


@pytest.mark.req("REQ-014")
async def test_req014_a_valid_request_replayed_after_6_minutes_is_refused_without_a_job(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    request = env.jira(JIRA_EVENT)
    async with http() as client:
        assert (await client.post(env.path("jira"), **request)).status_code == 200
        env.now = NOW + timedelta(minutes=6)
        late = await client.post(env.path("jira"), **request)

    assert (late.status_code, late.json()) == (401, FIXED_BODY)
    assert len(env.rows(JOBS)) == 1


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize(
    ("delta", "status"), [(timedelta(minutes=5), 200), (timedelta(minutes=-1), 200)]
)
async def test_req014_the_window_edges_are_5_minutes_back_and_1_minute_ahead(
    delta: timedelta, status: int, env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    env.now = NOW + delta
    async with http() as client:
        response = await client.post(env.path("jira"), **env.jira(JIRA_EVENT))

    assert response.status_code == status


@pytest.mark.req("REQ-014")
async def test_req014_the_same_delivery_twice_gives_200_one_job_and_one_stored_delivery(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    request = env.jira(JIRA_EVENT)
    async with http() as client:
        first = await client.post(env.path("jira"), **request)
        env.now = NOW + timedelta(minutes=2)
        second = await client.post(env.path("jira"), **request)

    assert (first.status_code, second.status_code) == (200, 200)
    assert len(env.rows(JOBS)) == 1
    assert env.rows(DELIVERIES)[0]["count"] == 1


@pytest.mark.req("REQ-014")
async def test_req014_a_new_delivery_of_the_same_record_adds_no_second_open_job(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    again = {**JIRA_EVENT, "timestamp": _millis(NOW) + 1}  # another body, so another delivery
    async with http() as client:
        await client.post(env.path("jira"), **env.jira(JIRA_EVENT))
        response = await client.post(env.path("jira"), **env.jira(again))

    assert response.status_code == 200
    assert env.rows(DELIVERIES)[0]["count"] == 2
    assert len(env.rows(JOBS)) == 1


@pytest.mark.req("REQ-014")
async def test_req014_a_verified_payload_without_a_usable_record_id_gives_200_and_no_job(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    bad = {**JIRA_EVENT, "issue": {"id": "10001; DROP TABLE x"}}
    async with http() as client:
        response = await client.post(env.path("jira"), **env.jira(bad))

    assert response.status_code == 200
    assert env.rows(JOBS) == []


@pytest.mark.req("REQ-014")
async def test_req014_a_large_body_is_refused_with_413_before_verification(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    async with http(webhook_max_body_bytes=64) as client:
        response = await client.post(env.path("jira"), **env.jira({**JIRA_EVENT, "pad": "x" * 200}))

    assert response.status_code == 413
    assert env.rows(JOBS) == []


@pytest.mark.req("REQ-014")
async def test_req014_a_chunked_body_over_the_limit_is_cut_off_with_413_and_no_job(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    request = env.jira({**JIRA_EVENT, "pad": "x" * 200})

    async def chunks() -> AsyncIterator[bytes]:  # no Content-Length: the stream is cut at the limit
        for start in range(0, len(request["content"]), 16):
            yield request["content"][start : start + 16]

    async with http(webhook_max_body_bytes=64) as client:
        response = await client.post(env.path("jira"), content=chunks(), headers=request["headers"])

    assert response.status_code == 413
    assert env.rows(JOBS) == []


@pytest.mark.req("REQ-014")
async def test_req014_hubspot_signs_the_query_string_too(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    body = json.dumps(HUBSPOT_EVENT, separators=(",", ":")).encode()
    stamp = str(_millis(env.now))
    uri = PUBLIC + env.path("hubspot") + "?portal=synthetic"
    mac = hmac.new(
        env.secret.encode(), b"POST" + uri.encode() + body + stamp.encode(), hashlib.sha256
    )
    headers = {
        "X-HubSpot-Signature-v3": base64.b64encode(mac.digest()).decode(),
        "X-HubSpot-Request-Timestamp": stamp,
    }
    async with http() as client:
        response = await client.post(
            env.path("hubspot") + "?portal=synthetic", content=body, headers=headers
        )
        plain = await client.post(env.path("hubspot"), content=body, headers=headers)

    assert (response.status_code, plain.status_code) == (200, 401)


@pytest.mark.req("REQ-014")
async def test_req014_a_rejection_logs_only_fixed_words_and_the_tenant(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    wrong = env.jira(JIRA_EVENT, secret=secrets.token_hex(16))
    stale = env.jira({**JIRA_EVENT, "timestamp": _millis(NOW - timedelta(minutes=6))})
    env.now = NOW
    async with http() as client:
        with structlog.testing.capture_logs() as logs:
            await client.post(env.path("jira"), **wrong)
            await client.post(env.path("jira"), **stale)
            await client.post(env.path("jira", "f" * 32), **wrong)
            await client.post(env.path("evil source", env.tenant_key), **wrong)

    seen = [
        {k: v for k, v in e.items() if k != "log_level"}
        for e in logs
        if e["event"] == "webhook_rejected"
    ]
    assert seen == [
        {
            "event": "webhook_rejected",
            "source": "jira",
            "tenant_id": TENANT,
            "reason": "bad_signature",
        },
        {"event": "webhook_rejected", "source": "jira", "tenant_id": TENANT, "reason": "bad_time"},
        {
            "event": "webhook_rejected",
            "source": "jira",
            "tenant_id": None,
            "reason": "unknown_tenant",
        },
        {
            "event": "webhook_rejected",
            "source": "unknown",
            "tenant_id": None,
            "reason": "unknown_tenant",
        },
    ]
    text_seen = json.dumps(logs, default=str)
    for hidden in (env.secret, env.tenant_key, wrong["headers"]["X-Hub-Signature"]):
        assert hidden not in text_seen


@pytest.mark.req("REQ-014")
async def test_req014_nothing_secret_reaches_the_response_or_the_logs(
    env: Env, http: Callable[..., httpx.AsyncClient]
) -> None:
    good = env.jira(JIRA_EVENT)
    bad = env.jira(JIRA_EVENT, secret=secrets.token_hex(16))
    async with http() as client:
        with structlog.testing.capture_logs() as logs:
            answers = [
                await client.post(env.path("jira"), **good),
                await client.post(env.path("jira"), **bad),
            ]

    seen = json.dumps(logs, default=str) + "".join(a.text for a in answers)
    for hidden in (
        env.secret,
        good["headers"]["X-Hub-Signature"],
        bad["headers"]["X-Hub-Signature"],
    ):
        assert hidden not in seen
    assert "10001" not in seen
    # After verification only the source, the tenant and the result class are logged.
    ok = [entry for entry in logs if entry["event"] == "webhook_received"]
    assert [(e["source"], e["tenant_id"], e["result"]) for e in ok] == [("jira", TENANT, "queued")]


@pytest.mark.req("REQ-014")
def test_req014_webhooks_need_a_credentials_key_and_an_https_public_url() -> None:
    base = {"aiad_env": "staging", "webhooks_enabled": True}
    with pytest.raises(ValueError, match="CREDENTIALS_ENCRYPTION_KEY"):
        Settings(**base, aiad_public_url=PUBLIC)  # type: ignore[arg-type]
    key = SecretStr(base64.b64encode(secrets.token_bytes(32)).decode())
    with pytest.raises(ValueError, match="https://"):
        Settings(**base, credentials_encryption_key=key, aiad_public_url="http://x.test")  # type: ignore[arg-type]
    assert Settings(aiad_env="dev", webhooks_enabled="").webhooks_enabled is False
    # Dev answers 404 (ADR-002): the flag cannot be on there.
    with pytest.raises(ValueError, match="AIAD_ENV is dev"):
        Settings(
            aiad_env="dev",
            webhooks_enabled=True,
            credentials_encryption_key=key,
            aiad_public_url=PUBLIC,
        )
