"""A real chat turn through create_app with only the provider faked (REQ-035, REQ-060)."""

import json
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
from aiad.ai_provider import ChatChunk, ToolCall, Usage
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER
from aiad.auth.session import SESSION_COOKIE, SessionInfo
from aiad.config import Settings
from aiad.main import create_app
from api.test_chat import _create, cap_rows, parse  # noqa: F401
from api.test_dashboards import _SECRET, _TOKEN, OTHER, OWNER, STRANGER, VIEWER, T, client_as, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

PRICES = '{"m": {"input_per_1m": 1, "output_per_1m": 2, "released": "2026-01-01"}}'
TOOLS = {
    "get_metric",
    "run_curated_sql",
    "search_knowledge",
    "resolve_entity",
    "query_dataset",
    "live_lookup_jira",
    "live_lookup_teamos",
    "live_lookup_moco",
    "live_lookup_hubspot",
    "show_chart",
    "read_dashboards",
    "propose_changes",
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
    user: str = OWNER,
) -> AsyncIterator[httpx.AsyncClient]:
    url = role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD")
    monkeypatch.setattr(Settings, "database_url", lambda self: make_url(url))
    monkeypatch.setattr(compose, "build_provider", lambda _: provider)
    engine = create_async_engine(url)

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(T, user, ("management",))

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
        for table in ("checkpoint_blobs", "checkpoint_writes", "checkpoints"):
            conn.execute(text(f"DELETE FROM agent.{table}"))  # noqa: S608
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


PROPOSE_SPEC = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Synthetic hours",
    "query": {"metric": "hours"},
    "layout": {"w": 4, "h": 3},
}


def tool_names(provider: FakeProvider) -> set[str]:
    return {t["function"]["name"] for t in provider.calls[0][1]}


async def _board(http: httpx.AsyncClient) -> str:
    return str((await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()["id"])


@pytest.fixture(autouse=True)
def _wipe_boards(db: str) -> Any:  # noqa: F811
    yield
    owner = create_engine(db)
    with owner.begin() as conn:
        for table in ("widget", "dashboard_share", "dashboard"):
            conn.execute(text(f"DELETE FROM app.{table}"))  # noqa: S608
    owner.dispose()


def propose_description(provider: FakeProvider) -> str:
    tools = {t["function"]["name"]: t["function"] for t in provider.calls[0][1]}
    return str(tools["propose_changes"]["description"])


def propose_call(steps: list[dict[str, Any]], board: str | None = None) -> ToolCall:
    target = {"dashboard_id": board} if board else {"new_title": "Team hours"}
    return ToolCall("c1", "propose_changes", json.dumps({**target, "steps": steps}))


ADD_STEP = {"op": "add", "spec": PROPOSE_SPEC}


@pytest.mark.req("REQ-042")
async def test_req042_the_dashboard_tools_are_always_on_and_an_owned_dashboard_is_the_hint(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plain, hinted = two_chunks(), two_chunks()
    async with running(db, configured(), monkeypatch, plain) as http:
        board = await _board(http)
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
    async with running(db, configured(), monkeypatch, hinted) as http:
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Hi", "dashboardId": board}
        )
    assert response.status_code == 200
    assert tool_names(plain) == TOOLS
    assert tool_names(hinted) == tool_names(plain)
    assert board not in propose_description(plain)
    assert board in propose_description(hinted)


@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-043")
async def test_req042_req043_a_proposal_event_comes_before_done_and_no_widget_is_written(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_as(db, OWNER) as mine:
        board = await _board(mine)
    call = propose_call([ADD_STEP], board)
    provider = FakeProvider(ChatChunk(tool_calls=(call,)), ChatChunk(usage=Usage(5, 3, Decimal(0))))
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Add hours", "dashboardId": board}
        )
    events = parse(response.text)
    names = [name for name, _ in events]
    assert "proposal" in names
    assert names.index("proposal") < names.index("done")
    proposal = dict(events)["proposal"]["proposal"]
    assert set(proposal) == {
        "id",
        "sessionId",
        "status",
        "hash",
        "dashboardId",
        "dashboardTitle",
        "isNewDashboard",
        "steps",
        "current",
    }
    assert proposal["sessionId"] == sid
    assert (proposal["dashboardId"], proposal["isNewDashboard"]) == (board, False)
    assert proposal["steps"][0]["spec"]["title"] == "Synthetic hours"
    assert proposal["current"] == {}
    assert proposal["status"] == "pending"
    assert "user_id" not in proposal
    owner = create_engine(db)
    with owner.begin() as conn:
        count = conn.execute(text("SELECT count(*) FROM app.widget")).scalar_one()
    owner.dispose()
    assert count == 0


@pytest.mark.req("REQ-042")
async def test_req042_a_chat_without_dashboard_id_proposes_a_new_dashboard(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeProvider(
        ChatChunk(tool_calls=(propose_call([ADD_STEP]),)), ChatChunk(usage=Usage(5, 3, Decimal(0)))
    )
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Build"})
    proposal = dict(parse(response.text))["proposal"]["proposal"]
    assert (proposal["dashboardId"], proposal["isNewDashboard"]) == (None, True)
    assert proposal["dashboardTitle"] == "Team hours"
    owner = create_engine(db)
    with owner.begin() as conn:
        count = conn.execute(text("SELECT count(*) FROM app.dashboard")).scalar_one()
    owner.dispose()
    assert count == 0


@pytest.mark.req("REQ-043")
async def test_req043_an_unknown_or_foreign_dashboard_is_404_and_calls_no_model(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages",
            json={"text": "Hi", "dashboardId": "00000000-0000-0000-0000-0000000000aa"},
        )
    assert response.status_code == 404
    assert response.json()["detail"] == "The dashboard does not exist."
    assert provider.calls == []


@pytest.mark.req("REQ-043")
async def test_req043_another_users_private_dashboard_is_404(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_as(db, OWNER) as theirs:
        board = await _board(theirs)
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider, VIEWER) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Hi", "dashboardId": board}
        )
    assert response.status_code == 404
    assert provider.calls == []


@pytest.mark.req("REQ-042")
async def test_req042_a_read_only_shared_dashboard_gives_no_hint_and_takes_no_proposal(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_as(db, OWNER) as theirs:
        board = await _board(theirs)
        await theirs.post(f"/api/dashboards/{board}/shares", json={"userIds": [VIEWER]})
    provider = FakeProvider(
        ChatChunk(tool_calls=(propose_call([ADD_STEP], board),)), ChatChunk(text="No.")
    )
    async with running(db, configured(), monkeypatch, provider, VIEWER) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Hi", "dashboardId": board}
        )
    assert response.status_code == 200
    assert board not in propose_description(provider)
    assert "proposal" not in [name for name, _ in parse(response.text)]


@pytest.mark.req("REQ-042")
async def test_req042_an_invalid_dashboard_id_is_422(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Hi", "dashboardId": "nope"}
        )
    assert response.status_code == 422
    assert provider.calls == []


@pytest.mark.req("REQ-042")
async def test_req042_a_change_loads_the_current_widget_and_a_foreign_widget_is_unknown(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with running(db, configured(), monkeypatch, two_chunks()) as http:
        board = await _board(http)
        other = await _board(http)
        mine = (await http.post(f"/api/dashboards/{board}/widgets", json=PROPOSE_SPEC)).json()
        theirs = (await http.post(f"/api/dashboards/{other}/widgets", json=PROPOSE_SPEC)).json()
        sid = await _create(http)

    async def propose(widget_id: str) -> list[tuple[str, dict[str, Any]]]:
        call = propose_call([{"op": "change", "widget_id": widget_id, "spec": PROPOSE_SPEC}], board)
        provider = FakeProvider(ChatChunk(tool_calls=(call,)), ChatChunk(text="No."))
        async with running(db, configured(), monkeypatch, provider) as http:
            response = await http.post(
                f"/api/chat/sessions/{sid}/messages", json={"text": "Edit", "dashboardId": board}
            )
        return parse(response.text)

    changed = dict(await propose(mine["id"]))["proposal"]["proposal"]
    assert changed["steps"][0]["widget_id"] == mine["id"]
    assert changed["current"] == {mine["id"]: mine["spec"]}
    for foreign in (theirs["id"], "not-a-uuid"):
        assert "proposal" not in [name for name, _ in await propose(foreign)]


@pytest.mark.req("REQ-043")
async def test_req043_another_tenants_dashboard_is_404(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_as(db, STRANGER, tenant=OTHER) as theirs:
        board = await _board(theirs)
    provider = two_chunks()
    async with running(db, configured(), monkeypatch, provider) as http:
        sid = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{sid}/messages", json={"text": "Hi", "dashboardId": board}
        )
    assert response.status_code == 404
    assert provider.calls == []


@pytest.mark.req("REQ-042")
async def test_req042_a_later_text_only_turn_does_not_repeat_the_proposal(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_as(db, OWNER) as mine:
        board = await _board(mine)
    call = propose_call([ADD_STEP], board)
    first = FakeProvider(ChatChunk(tool_calls=(call,)), ChatChunk(usage=Usage(5, 3, Decimal(0))))
    async with running(db, configured(), monkeypatch, first) as http:
        sid = await _create(http)
        body = {"text": "Add hours", "dashboardId": board}
        one = await http.post(f"/api/chat/sessions/{sid}/messages", json=body)
    assert "proposal" in [name for name, _ in parse(one.text)]

    async with running(db, configured(), monkeypatch, two_chunks()) as http:
        body = {"text": "Thanks", "dashboardId": board}
        two = await http.post(f"/api/chat/sessions/{sid}/messages", json=body)
    names = [name for name, _ in parse(two.text)]
    assert "proposal" not in names
    assert names[-1] == "done"
