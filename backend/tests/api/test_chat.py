"""Chat sessions and the SSE stream on a migrated database (REQ-035, REQ-036, REQ-040)."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.responses import StreamingResponse

from agent.test_graph import FakeModel, call, model
from agent.test_resume import Scripted
from agent.test_stream import get_metric
from aiad.agent import stream as agent_stream
from aiad.agent.checkpointer import thread_id
from aiad.agent.fair_share import FairShareLimiter
from aiad.agent.graph import build_graph
from aiad.agent.prompts import LANGUAGE_NOTE, STOP_MESSAGE, SYSTEM_PROMPT
from aiad.agent.provider_gate import ProviderGate, estimate_tokens
from aiad.agent.thread_lock import ThreadBusyError, thread_lock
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
    answer_timeout: int = 30,
    tpm_limit: int | None = None,
) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, user, roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
        ai_answer_timeout_seconds=answer_timeout,
        ai_provider_tpm_limit=tpm_limit,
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
    assert events[2][1]["sources"]["metrics"] == [{"key": "hours"}]


@pytest.mark.req("REQ-036")
async def test_req036_reopened_answers_carry_only_the_sources_of_their_own_turn(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()  # each turn builds its own model, as in production
    async with chat_as(db, OWNER, turns(saver, call("hours"), AIMessage("Hours are 42."))) as http:
        sid = await _create(http)
        streamed = parse(
            (await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hours?"})).text
        )
    async with chat_as(db, OWNER, turns(saver, AIMessage("Hello again."))) as http:
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Thanks"})
        messages = (await http.get(f"/api/chat/sessions/{sid}")).json()["messages"]

    sources = next(data["sources"] for name, data in streamed if name == "sources")
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert messages[1]["sources"] == sources
    assert "sources" not in messages[0]
    assert "sources" not in messages[3]


@pytest.mark.req("REQ-040")
async def test_req040_sources_of_a_saved_answer_are_not_served_to_other_users(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    factory = turns(saver, call("hours"), AIMessage("Hours are 42."))
    async with chat_as(db, OWNER, factory) as mine:
        sid = await _create(mine)
        await mine.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hours?"})
    async with chat_as(db, VIEWER, turns(saver, AIMessage("Hi"))) as same_tenant:
        colleague = await same_tenant.get(f"/api/chat/sessions/{sid}")
    async with chat_as(db, STRANGER, turns(saver), tenant="ew-tec") as other_tenant:
        stranger = await other_tenant.get(f"/api/chat/sessions/{sid}")

    assert [colleague.status_code, stranger.status_code] == [404, 404]
    assert "sources" not in colleague.text + stranger.text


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


@pytest.fixture
def cap_rows(db: str) -> Any:  # noqa: F811
    owner = create_engine(db)

    def setup(token_cap: int | None, used: int) -> None:
        with owner.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO app.ai_cap (tenant_id, monthly_token_cap) VALUES (:t, :c)"
                    " ON CONFLICT (tenant_id) DO UPDATE SET monthly_token_cap = :c"
                ),
                {"t": T, "c": token_cap},
            )
            conn.execute(
                text(
                    "INSERT INTO app.audit_event (tenant_id, user_id, step_type, tokens_in,"
                    " tokens_out, cost_usd, status) VALUES (:t, :u, 'model_call', :n, 0, 0, 'ok')"
                ),
                {"t": T, "u": OWNER, "n": used},
            )

    yield setup
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id = :t"), {"t": T})
        conn.execute(text("DELETE FROM app.ai_cap WHERE tenant_id = :t"), {"t": T})
    owner.dispose()


def counting_turns(provider: Any) -> TurnFactory:
    @asynccontextmanager
    async def factory(_: Any) -> AsyncIterator[Turn]:
        yield Turn(build_graph(provider, [get_metric], InMemorySaver()))

    return factory


@pytest.mark.req("REQ-060")
@pytest.mark.req("REQ-081")
async def test_req060_req081_question_at_the_cap_gets_429_and_no_provider_call(
    db: str,  # noqa: F811
    cap_rows: Any,
) -> None:
    cap_rows(1000, 1000)
    provider = model(AIMessage("never"))
    async with chat_as(db, OWNER, counting_turns(provider)) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
    assert response.status_code == 429
    assert response.headers["content-type"] == "application/problem+json"
    assert "monthly AI limit" in response.json()["detail"]
    assert provider.calls == 0


@pytest.mark.req("REQ-060")
async def test_req060_a_saved_cap_applies_to_the_next_question(
    db: str,  # noqa: F811
    cap_rows: Any,
) -> None:
    cap_rows(None, 500)
    provider = model(AIMessage("answer"))
    admin = ("admin", "management")
    async with chat_as(db, OWNER, counting_turns(provider), roles=admin) as http:
        sid = await _create(http)
        url = f"/api/chat/sessions/{sid}/messages"
        assert (await http.post(url, json={"text": "Hi"})).status_code == 200
        assert (
            await http.put("/api/admin/ai-caps", json={"monthlyTokenCap": 400})
        ).status_code == 200
        blocked = await http.post(url, json={"text": "Again"})
    assert blocked.status_code == 429
    assert provider.calls == 1


def _thread_of(session_id: str) -> str:
    return thread_id(T, OWNER, session_id)


async def _is_free(http: httpx.AsyncClient, session_id: str) -> bool:
    engine = http._transport.app.state.engine  # type: ignore[attr-defined]  # noqa: SLF001
    try:
        async with thread_lock(engine, _thread_of(session_id), wait_seconds=0):
            return True
    except ThreadBusyError:
        return False


@pytest.mark.req("REQ-035")
async def test_req035_a_busy_thread_gets_409_and_no_turn_starts(db: str) -> None:  # noqa: F811
    started: list[int] = []
    inner = turns(InMemorySaver(), AIMessage("Hello."))

    @asynccontextmanager
    async def counting(context: Any) -> AsyncIterator[Turn]:
        started.append(1)
        async with inner(context) as turn:
            yield turn

    async with chat_as(db, OWNER, counting) as http:
        sid = await _create(http)
        engine = http._transport.app.state.engine  # type: ignore[attr-defined]  # noqa: SLF001
        async with thread_lock(engine, _thread_of(sid), wait_seconds=0):
            busy = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        title = (await http.get("/api/chat/sessions")).json()[0]["title"]
        free = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    assert busy.status_code == 409
    assert busy.headers["content-type"].startswith("application/problem+json")
    assert "still running" in busy.json()["detail"]
    assert title == ""
    assert started == [1]
    assert free.status_code == 200


@pytest.mark.req("REQ-035")
async def test_req035_the_lock_is_released_after_a_normal_and_a_failed_stream(
    db: str,  # noqa: F811
) -> None:
    @asynccontextmanager
    async def broken(_: Any) -> AsyncIterator[Turn]:
        raise RuntimeError("synthetic failure")
        yield  # pragma: no cover

    async with chat_as(db, OWNER, turns(InMemorySaver(), AIMessage("Hello."))) as http:
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        after_normal = await _is_free(http, sid)
    async with chat_as(db, OWNER, broken) as http:
        sid = await _create(http)
        with pytest.raises(RuntimeError):
            await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        after_failed = await _is_free(http, sid)

    assert (after_normal, after_failed) == (True, True)


async def _ignore(_: Any) -> None: ...


async def _raw_post(
    http: httpx.AsyncClient,
    session_id: str,
    send: Any,
    disconnect_after: float,
) -> None:
    """Drive the ASGI app by hand: the client sends one message, then goes away."""
    body = json.dumps({"text": "Hi"}).encode()
    sent = [{"type": "http.request", "body": body, "more_body": False}]

    async def receive() -> dict[str, Any]:
        if sent:
            return sent.pop()
        await asyncio.sleep(disconnect_after)  # the stream is running and holds the lock
        return {"type": "http.disconnect"}

    headers = {
        "cookie": f"{SESSION_COOKIE}=synthetic; {CSRF_COOKIE}={_TOKEN}",
        "origin": "http://test",
        CSRF_HEADER.lower(): _TOKEN,
        "content-type": "application/json",
        "content-length": str(len(body)),
    }
    path = f"/api/chat/sessions/{session_id}/messages"
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "scheme": "http",
        "server": ("test", 80),
        "client": ("127.0.0.1", 1),
        "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
    }
    await http._transport.app(scope, receive, send)  # type: ignore[attr-defined]  # noqa: SLF001


@pytest.mark.req("REQ-035")
async def test_req035_the_lock_is_released_after_a_client_disconnect(db: str) -> None:  # noqa: F811
    slow = Scripted(script=[AIMessage("late")], slow=1, seen=[])
    async with chat_as(db, OWNER, turns(InMemorySaver(), AIMessage("x"))) as http:
        sid = await _create(http)
        app = http._transport.app  # type: ignore[attr-defined]  # noqa: SLF001

        @asynccontextmanager
        async def slow_turn(_: Any) -> AsyncIterator[Turn]:
            yield Turn(build_graph(slow, [get_metric], InMemorySaver()))

        app.state.chat_turns = slow_turn
        await _raw_post(http, sid, _ignore, disconnect_after=0.5)
        free = await _is_free(http, sid)

    assert free


@pytest.mark.req("REQ-035")
async def test_req035_the_chat_turn_uses_the_configured_answer_timeout(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[float] = []
    real = agent_stream.run_events

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(kwargs["timeout_seconds"])
        return real(*args, **kwargs)

    monkeypatch.setattr("aiad.api.chat.run_events", spy)
    async with chat_as(
        db, OWNER, turns(InMemorySaver(), AIMessage("Hello.")), answer_timeout=7
    ) as http:
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    assert seen == [7]


@pytest.mark.req("REQ-035")
async def test_req035_the_lock_is_released_when_the_response_never_starts(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Unstarted(StreamingResponse):
        """Sends an empty reply and runs only the background task; the body never streams."""

        async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            held = not await _is_free(http, sid)
            await self.background()  # type: ignore[misc]
            assert held

    monkeypatch.setattr("aiad.api.chat.StreamingResponse", Unstarted)
    async with chat_as(db, OWNER, turns(InMemorySaver(), AIMessage("Hello."))) as http:
        sid = await _create(http)
        await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        free = await _is_free(http, sid)

    assert free


def limited_turns(limiter: FairShareLimiter, *script: AIMessage) -> TurnFactory:
    @asynccontextmanager
    async def factory(context: Any) -> AsyncIterator[Turn]:
        gate = ProviderGate(limiter, context.tenant_id)
        yield Turn(build_graph(model(*script), [get_metric], InMemorySaver(), before_provider=gate))

    return factory


# The estimate of the first provider call of the question "Hi". The limits of the tests
# below follow it, so a longer system prompt does not change what they check.
FIRST_CALL_TOKENS = estimate_tokens(
    [SystemMessage(SYSTEM_PROMPT), HumanMessage("Hi"), SystemMessage(LANGUAGE_NOTE)]
)


async def _ask(http: httpx.AsyncClient, text_: str = "Hi") -> httpx.Response:
    sid = await _create(http)
    return await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": text_})


@pytest.mark.req("REQ-081")
async def test_req081_a_tenant_over_its_share_gets_429_with_retry_after_and_the_other_is_served(
    db: str,  # noqa: F811
) -> None:
    # Room for four calls: with two active tenants the share is two calls.
    limit = 4 * FIRST_CALL_TOKENS
    limiter = FairShareLimiter(limit, clock=lambda: 0.0)
    factory = limited_turns(limiter, AIMessage("Hello."))
    async with (
        chat_as(db, OWNER, factory, tpm_limit=limit) as mine,
        chat_as(db, STRANGER, factory, tenant="ew-tec", tpm_limit=limit) as other,
    ):
        assert (await _ask(mine)).status_code == 200
        assert (await _ask(mine)).status_code == 200
        assert (await _ask(other)).status_code == 200  # a second tenant is now active
        refused = await _ask(mine)
    assert refused.status_code == 429
    assert refused.headers["content-type"] == "application/problem+json"
    assert refused.headers["retry-after"] == "60"
    assert refused.json()["status"] == 429
    assert "detail" in refused.json()


@pytest.mark.req("REQ-081")
async def test_req081_a_refusal_after_the_stream_started_ends_the_turn_with_an_error_event(
    db: str,  # noqa: F811
) -> None:
    # The share of two active tenants holds the first call, not the second one too.
    limit = 3 * FIRST_CALL_TOKENS
    limiter = FairShareLimiter(limit, clock=lambda: 0.0)
    limiter.acquire("ew-tec", 1010)  # a second tenant is active
    factory = limited_turns(limiter, call("revenue"), AIMessage("Revenue is 42."))
    async with chat_as(db, OWNER, factory, tpm_limit=limit) as http:
        response = await _ask(http)
    assert response.status_code == 200
    events = parse(response.text)
    errors = [data for name, data in events if name == "error"]
    assert errors[0]["code"] == "fair_share_exceeded"
    assert errors[0]["retryAfter"] == 60
    assert events[-1][0] == "done"
    assert not any(name == "token" for name, _ in events)


@pytest.mark.req("REQ-081")
async def test_req081_an_oversized_estimate_is_capped_and_the_response_is_not_a_500(
    db: str,  # noqa: F811
) -> None:
    limiter = FairShareLimiter(500, clock=lambda: 0.0)
    factory = limited_turns(limiter, AIMessage("Hello."))
    async with chat_as(db, OWNER, factory, tpm_limit=500) as http:
        response = await _ask(http)
    assert response.status_code == 200
    assert ("token", {"event": "token", "text": "Hello."}) in parse(response.text)


@pytest.mark.req("REQ-081")
async def test_req081_without_a_limit_the_stream_starts_at_once_and_nothing_is_refused(
    db: str,  # noqa: F811
) -> None:
    async with chat_as(db, OWNER, turns(InMemorySaver(), AIMessage("Hello."))) as http:
        responses = [await _ask(http) for _ in range(3)]
    assert [r.status_code for r in responses] == [200, 200, 200]


class Held(FakeModel):
    """A provider that answers only after the test lets it."""

    release: Any = None

    async def _agenerate(self, *args: Any, **kwargs: Any) -> Any:
        await self.release.wait()
        return await super()._agenerate(*args, **kwargs)


def watched(limiter: FairShareLimiter, closed: list[str], m: FakeModel) -> TurnFactory:
    @asynccontextmanager
    async def factory(context: Any) -> AsyncIterator[Turn]:
        gate = ProviderGate(limiter, context.tenant_id)
        try:
            yield Turn(build_graph(m, [get_metric], InMemorySaver(), before_provider=gate))
        finally:
            closed.append("closed")

    return factory


def _others(before: set[asyncio.Task[Any]]) -> set[asyncio.Task[Any]]:
    return {t for t in asyncio.all_tasks() if t not in before and not t.done()}


@pytest.mark.req("REQ-081")
async def test_req081_with_the_limiter_on_the_answer_timeout_stops_the_turn(
    db: str,  # noqa: F811
) -> None:
    limiter = FairShareLimiter(60000, clock=lambda: 0.0)
    slow = model(AIMessage("late"), delay=5)
    async with chat_as(
        db, OWNER, watched(limiter, [], slow), tpm_limit=60000, answer_timeout=1
    ) as http:
        response = await _ask(http)
    assert response.status_code == 200
    events = parse(response.text)
    assert ("error", {"event": "error", "text": STOP_MESSAGE}) in events
    assert events[-1][0] == "done"


@pytest.mark.req("REQ-081")
async def test_req081_a_refused_first_call_gets_429_and_the_turn_is_closed(
    db: str,  # noqa: F811
) -> None:
    limiter = FairShareLimiter(4000, clock=lambda: 0.0)
    limiter.acquire("ew-tec", 1500)  # a second tenant is active
    limiter.acquire(T, 1500)
    closed: list[str] = []
    before = set(asyncio.all_tasks())
    async with chat_as(
        db, OWNER, watched(limiter, closed, model(AIMessage("x"))), tpm_limit=4000
    ) as http:
        sid = await _create(http)
        refused = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})
        free = await _is_free(http, sid)
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "60"
    assert closed == ["closed"]
    assert free
    assert not _others(before)


@pytest.mark.req("REQ-081")
async def test_req081_the_response_starts_when_the_first_call_is_granted_not_at_the_first_token(
    db: str,  # noqa: F811
) -> None:
    limiter = FairShareLimiter(60000, clock=lambda: 0.0)
    release = asyncio.Event()
    held = Held(script=[AIMessage("Hello.")], seen=[], release=release)
    started = asyncio.Event()

    async def send(message: Any) -> None:
        if message["type"] == "http.response.start":
            started.set()
            release.set()  # a response that started only at the first token would never get here

    async with chat_as(db, OWNER, watched(limiter, [], held), tpm_limit=60000) as http:
        sid = await _create(http)
        await asyncio.wait_for(_raw_post(http, sid, send, disconnect_after=0.2), 10)
    assert started.is_set()


@pytest.mark.req("REQ-081")
async def test_req081_a_granted_first_call_with_refused_tools_then_a_refused_second_call_is_200(
    db: str,  # noqa: F811
) -> None:
    limit = 3 * FIRST_CALL_TOKENS  # the share holds the first call, not the second one too
    limiter = FairShareLimiter(limit, clock=lambda: 0.0)
    limiter.acquire("ew-tec", 1010)  # a second tenant is active
    unknown = AIMessage("", tool_calls=[{"name": "not_a_tool", "args": {}, "id": "x"}])
    async with chat_as(
        db, OWNER, limited_turns(limiter, unknown, AIMessage("Hello.")), tpm_limit=limit
    ) as http:
        response = await _ask(http)
    assert response.status_code == 200
    events = parse(response.text)
    errors = [data for name, data in events if name == "error"]
    assert errors[0]["code"] == "fair_share_exceeded"
    assert events[-1][0] == "done"


@pytest.mark.req("REQ-081")
async def test_req081_a_disconnect_in_mid_stream_cancels_the_turn_task_and_frees_the_lock(
    db: str,  # noqa: F811
) -> None:
    limiter = FairShareLimiter(60000, clock=lambda: 0.0)
    closed: list[str] = []
    slow = model(AIMessage("late"), delay=30)
    before = set(asyncio.all_tasks())
    async with chat_as(db, OWNER, watched(limiter, closed, slow), tpm_limit=60000) as http:
        sid = await _create(http)
        await _raw_post(http, sid, _ignore, disconnect_after=0.5)
        free = await _is_free(http, sid)
    assert free
    assert closed == ["closed"]
    assert not _others(before)
