"""Chat sessions and the SSE stream on a migrated database (REQ-035, REQ-036, REQ-040)."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from agent.test_graph import call, model
from agent.test_stream import get_metric
from aiad.agent.graph import build_graph
from aiad.api.chat import Turn, TurnFactory
from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER
from aiad.auth.session import SESSION_COOKIE, SessionInfo
from aiad.config import Settings
from aiad.main import create_app
from api.test_dashboards import _SECRET, _TOKEN, ADMIN_ONLY, OWNER, STRANGER, VIEWER, T, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration


def turns(saver: InMemorySaver, *script: AIMessage) -> TurnFactory:
    @asynccontextmanager
    async def factory(_: Any) -> AsyncIterator[Turn]:
        yield Turn(build_graph(model(*script), [get_metric], saver))

    return factory


@asynccontextmanager
async def chat_as(
    url: str,
    user: str,
    factory: TurnFactory | None,
    tenant: str = T,
    roles: tuple[str, ...] = ("management",),
    csrf: bool = True,
) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, user, roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)
    app.state.chat_turns = factory
    headers = {"Origin": "http://test", **({CSRF_HEADER: _TOKEN} if csrf else {})}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers=headers,
    ) as http:
        yield http
    await engine.dispose()


def parse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        if "event" in lines:
            events.append((lines["event"], json.loads(lines["data"])))
    return events


@pytest.fixture(autouse=True)
def _wipe_sessions(db: str) -> Any:  # noqa: F811
    yield
    owner = create_engine(db)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.chat_session"))
    owner.dispose()


async def _create(http: httpx.AsyncClient) -> str:
    return str((await http.post("/api/chat/sessions")).json()["id"])


@pytest.mark.req("REQ-035")
async def test_req035_question_streams_a_token_before_done(db: str) -> None:  # noqa: F811
    factory = turns(InMemorySaver(), AIMessage("Hello."))
    async with chat_as(db, OWNER, factory) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    assert [name for name, _ in parse(response.text)] == ["token", "done"]


@pytest.mark.req("REQ-036")
async def test_req036_sources_event_comes_before_done(db: str) -> None:  # noqa: F811
    factory = turns(InMemorySaver(), call("hours"), AIMessage("Hours are 42."))
    async with chat_as(db, OWNER, factory) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hours?"})

    events = parse(response.text)
    assert [name for name, _ in events] == ["status", "token", "sources", "done"]
    assert events[2][1]["sources"]["metrics"][0]["version"] == 3


@pytest.mark.req("REQ-040")
async def test_req040_another_user_gets_404_for_my_session(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    async with chat_as(db, OWNER, turns(saver, AIMessage("Hi"))) as mine:
        sid = await _create(mine)
    async with chat_as(db, VIEWER, turns(saver, AIMessage("Hi"))) as other:
        results = [
            await other.get(f"/api/chat/sessions/{sid}"),
            await other.delete(f"/api/chat/sessions/{sid}"),
            await other.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"}),
        ]
        listing = (await other.get("/api/chat/sessions")).json()
    async with chat_as(db, OWNER, turns(saver, AIMessage("Hi"))) as mine:
        still_there = await mine.get(f"/api/chat/sessions/{sid}")

    assert [r.status_code for r in results] == [404, 404, 404]
    assert listing == []
    assert still_there.status_code == 200


@pytest.mark.req("REQ-040")
async def test_req040_another_tenant_gets_404(db: str) -> None:  # noqa: F811
    async with chat_as(db, OWNER, None) as mine:
        sid = await _create(mine)
    async with chat_as(db, STRANGER, None, tenant="ew-tec") as other:
        response = await other.get(f"/api/chat/sessions/{sid}")
    assert response.status_code == 404


@pytest.mark.req("REQ-040")
async def test_req040_history_survives_a_new_app_instance(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    async with chat_as(db, OWNER, turns(saver, AIMessage("First answer."))) as first:
        sid = await _create(first)
        await first.post(f"/api/chat/sessions/{sid}/messages", json={"text": "First question"})
    async with chat_as(db, OWNER, turns(saver, AIMessage("Second answer."))) as restarted:
        await restarted.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Second"})
        body = (await restarted.get(f"/api/chat/sessions/{sid}")).json()

    assert [m["text"] for m in body["messages"]] == [
        "First question",
        "First answer.",
        "Second",
        "Second answer.",
    ]
    assert body["session"]["title"] == "First question"


@pytest.mark.req("REQ-040")
async def test_req040_delete_removes_the_session_and_its_history(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    async with chat_as(db, OWNER, turns(saver, AIMessage("Hi"))) as http:
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        deleted = await http.delete(f"/api/chat/sessions/{sid}")
        after = await http.get(f"/api/chat/sessions/{sid}")
    assert deleted.status_code == 204
    assert after.status_code == 404
    assert not saver.storage


@pytest.mark.req("REQ-053")
async def test_req053_admin_only_user_gets_403(db: str) -> None:  # noqa: F811
    async with chat_as(db, ADMIN_ONLY, None, roles=("admin",)) as http:
        assert (await http.get("/api/chat/sessions")).status_code == 403
        assert (await http.post("/api/chat/sessions")).status_code == 403


@pytest.mark.req("REQ-068")
async def test_req068_post_without_csrf_token_is_rejected(db: str) -> None:  # noqa: F811
    async with chat_as(db, OWNER, None, csrf=False) as http:
        assert (await http.post("/api/chat/sessions")).status_code == 403


@pytest.mark.req("REQ-035")
async def test_req035_message_validation_and_unconfigured_agent(db: str) -> None:  # noqa: F811
    async with chat_as(db, OWNER, None) as http:
        sid = await _create(http)
        empty = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": ""})
        unconfigured = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
    assert empty.status_code == 422
    assert unconfigured.status_code == 503
