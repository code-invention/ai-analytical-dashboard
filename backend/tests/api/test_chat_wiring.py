"""A real chat turn through create_app with only the provider faked (REQ-035, REQ-060)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from agent.test_chat_model import FakeProvider
from aiad.agent import compose
from aiad.agent.compose import build_turn_factory
from aiad.agent.guard import CapGuard
from aiad.ai_provider import ChatChunk, Usage
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER
from aiad.auth.session import SESSION_COOKIE, SessionInfo
from aiad.config import Settings
from aiad.main import create_app
from api.test_chat import _create, cap_rows, parse  # noqa: F401
from api.test_dashboards import _SECRET, _TOKEN, OWNER, T, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

PRICES = '{"m": {"input_per_1m": 1, "output_per_1m": 2, "released": "2026-01-01"}}'
TOOLS = {
    "get_metric",
    "run_curated_sql",
    "search_knowledge",
    "resolve_entity",
    "live_lookup_jira",
    "live_lookup_teamos",
    "live_lookup_moco",
    "live_lookup_hubspot",
}


def settings(**extra: Any) -> Settings:
    return Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
        **extra,
    )


def configured() -> Settings:
    return settings(
        ai_provider="openai",
        openai_base_url="https://eu.example.test/v1",
        openai_api_key=SecretStr("synthetic-key"),
        ai_chat_model="m",
        ai_small_model="m",
        ai_embedding_model="m",
        ai_price_table=PRICES,
    )


@asynccontextmanager
async def running(
    db: str,  # noqa: F811
    cfg: Settings,
    monkeypatch: pytest.MonkeyPatch,
    provider: FakeProvider,
) -> AsyncIterator[httpx.AsyncClient]:
    url = role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD")
    monkeypatch.setattr(Settings, "database_url", lambda self: make_url(url))
    monkeypatch.setattr(compose, "build_provider", lambda _: provider)
    engine = create_async_engine(url)

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(T, OWNER, ("management",))

    app = create_app(cfg, engine=engine, session_lookup=lookup)
    headers = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
            headers=headers,
        ) as http,
    ):
        yield http


def two_chunks() -> FakeProvider:
    usage = Usage(120, 30, Decimal("0.0001"))
    return FakeProvider(ChatChunk(text="Hello "), ChatChunk(text="there."), ChatChunk(usage=usage))


@pytest.fixture(autouse=True)
def _wipe(db: str) -> Any:  # noqa: F811
    yield
    owner = create_engine(db)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.chat_session"))
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id = :t"), {"t": T})
    owner.dispose()


@pytest.mark.req("REQ-035")
@pytest.mark.req("REQ-060")
async def test_req035_req060_a_real_turn_streams_tokens_and_audits_the_counts(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    names = [name for name, _ in parse(response.text)]
    assert response.status_code == 200
    assert names[-1] == "done"
    assert "error" not in names
    assert names.index("token") < names.index("done")
    assert names.count("token") >= 1
    owner = create_engine(db)
    with owner.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT tokens_in, tokens_out FROM app.audit_event"
                " WHERE tenant_id = :t AND step_type = 'model_call'"
            ),
            {"t": T},
        ).all()
    owner.dispose()
    assert [tuple(r) for r in rows] == [(120, 30)]


@pytest.mark.req("REQ-035")
async def test_req035_the_composed_turn_has_exactly_the_agreed_tools(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    sent = provider.calls[0][1]
    assert {t["function"]["name"] for t in sent} == TOOLS


@pytest.mark.req("REQ-035")
async def test_req035_without_ai_provider_the_chat_answers_503(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with running(db, settings(), monkeypatch, two_chunks()) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
    assert response.status_code == 503
    assert response.json()["detail"] == "The AI assistant is not configured."


@pytest.mark.req("REQ-060")
async def test_req060_a_tenant_at_its_cap_gets_a_refusal_and_no_model_call(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    cap_rows: Any,  # noqa: F811
) -> None:
    cap_rows(1000, 1000)
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
    assert response.status_code == 429
    assert provider.calls == []


@pytest.mark.req("REQ-035")
def test_req035_unset_provider_gives_no_factory_and_a_bad_config_fails_at_start() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    assert build_turn_factory(settings(), engine, cap_guard=CapGuard(engine)) is None
    bad = configured().model_copy(update={"ai_price_table": "{}"})
    with pytest.raises(ValueError, match="AI_PRICE_TABLE"):
        build_turn_factory(bad, engine, cap_guard=CapGuard(engine))
