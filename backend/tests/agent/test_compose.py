"""The composed turn without a database: checkpointer seam and cap guard (REQ-040, REQ-060)."""

from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine

from agent.test_chat_model import FakeProvider
from aiad.agent import compose
from aiad.agent.compose import build_turn_factory
from aiad.agent.graph import GuardCheck, ask
from aiad.agent.guard import CAP_MESSAGE, CapGuard, CapReachedError
from aiad.ai_provider import ChatChunk, ToolCall, Usage
from aiad.config import Settings
from aiad.tenancy.context import TenantContext

CONTEXT = TenantContext("tenant-one", "user-a", ("management",))
PRICES = '{"m": {"input_per_1m": 1, "output_per_1m": 2, "released": "2026-01-01"}}'


class StubGuard(CapGuard):
    def __init__(self, refusal: str | None) -> None:
        self._refusal = refusal

    def guard_check(self, context: TenantContext) -> GuardCheck:
        async def check() -> str | None:
            return self._refusal

        return check


class BlockingGuard(StubGuard):
    def __init__(self) -> None:
        super().__init__(None)
        self.checked = 0

    async def ensure_under_cap(self, context: TenantContext) -> Any:
        self.checked += 1
        raise CapReachedError(CAP_MESSAGE)


class NoAudit:
    def __init__(self, _: Any) -> None: ...

    async def write(self, event: Any) -> None:
        return None


def configured() -> Settings:
    return Settings(
        aiad_env="dev",
        ai_provider="openai",
        openai_base_url="https://eu.example.test/v1",
        openai_api_key=SecretStr("synthetic-key"),
        ai_chat_model="m",
        ai_small_model="m",
        ai_embedding_model="m",
        ai_price_table=PRICES,
    )


def provider() -> FakeProvider:
    usage = Usage(5, 3, Decimal("0.0001"))
    return FakeProvider(ChatChunk(text="Hello."), ChatChunk(usage=usage))


@pytest.fixture(autouse=True)
def _no_audit_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(compose, "AuditWriter", NoAudit)

    def boom(*_: Any) -> Any:
        raise AssertionError("the Postgres checkpointer must not open")

    monkeypatch.setattr(compose, "open_checkpointer", boom)


@pytest.mark.req("REQ-040")
async def test_req040_an_in_memory_factory_keeps_the_postgres_checkpointer_closed() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    saver = InMemorySaver()
    opened: list[TenantContext] = []

    @asynccontextmanager
    async def memory(context: TenantContext) -> AsyncIterator[InMemorySaver]:
        opened.append(context)
        yield saver

    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=StubGuard(None),
        provider=provider(),
        checkpointer_factory=memory,
    )
    assert factory is not None
    async with factory(CONTEXT) as turn:
        answer = await ask(turn.graph, "Hi", "thread-1")

    assert answer == "Hello."
    assert opened == [CONTEXT]
    assert list(saver.list(None))  # the turn wrote to the memory saver


@pytest.mark.req("REQ-060")
async def test_req060_the_composed_graph_refuses_at_the_cap_and_calls_no_model() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    fake = provider()
    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=StubGuard(CAP_MESSAGE),
        provider=fake,
        checkpointer_factory=lambda _: _memory(),
    )
    assert factory is not None
    async with factory(CONTEXT) as turn:
        answer = await ask(turn.graph, "Hi", "thread-2")

    assert answer == CAP_MESSAGE
    assert fake.calls == []


@asynccontextmanager
async def _memory() -> AsyncIterator[InMemorySaver]:
    yield InMemorySaver()


class Scripted(FakeProvider):
    """One list of chunks per model call."""

    def __init__(self, *rounds: tuple[ChatChunk, ...]) -> None:
        super().__init__()
        self.rounds = list(rounds)

    async def chat_stream(
        self, messages: Sequence[Any], tools: Sequence[Any] = ()
    ) -> AsyncIterator[ChatChunk]:
        self.calls.append((list(messages), list(tools)))
        for chunk in self.rounds[len(self.calls) - 1]:
            yield chunk


class FakeConnector:
    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {"comment": "synthetic-lookup-secret-42"}


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-040")
async def test_req039_req040_a_composed_lookup_leaves_no_result_in_the_checkpoint() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    usage = ChatChunk(usage=Usage(5, 3, Decimal("0.0001")))
    call = ToolCall("c1", "live_lookup_jira", '{"kind": "comments", "issue_key": "SYN-1"}')
    fake = Scripted((ChatChunk(tool_calls=(call,)), usage), (ChatChunk(text="Done."), usage))
    opened: list[tuple[str, str]] = []

    @asynccontextmanager
    async def open_it(tenant: str, source: str) -> AsyncIterator[Any]:
        opened.append((tenant, source))
        yield FakeConnector()

    saver = InMemorySaver()

    @asynccontextmanager
    async def memory(_: TenantContext) -> AsyncIterator[InMemorySaver]:
        yield saver

    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=StubGuard(None),
        provider=fake,
        checkpointer_factory=memory,
        open_connector=lambda _: open_it,
    )
    assert factory is not None
    async with factory(CONTEXT) as turn:
        answer = await ask(turn.graph, "Hi", "thread-3")

    assert answer == "Done."
    assert opened == [("tenant-one", "jira")]
    seen = "".join(repr(m) for m in fake.calls[1][0])
    assert "synthetic-lookup-secret-42" in seen  # the model of this turn read the result
    stored = repr(list(saver.list(None))) + repr(saver.writes) + repr(saver.blobs)
    assert "synthetic-lookup-secret-42" not in stored


@pytest.mark.req("REQ-060")
@pytest.mark.req("REQ-081")
async def test_req060_req081_cap_each_model_call_stops_a_turn_at_the_cap() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    fake = provider()
    guard = BlockingGuard()
    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=guard,
        provider=fake,
        checkpointer_factory=lambda _: _memory(),
    )
    assert factory is not None
    async with factory(CONTEXT, cap_each_model_call=True) as turn:
        with pytest.raises(CapReachedError):
            await ask(turn.graph, "Hi", "thread-4")

    assert fake.calls == []
    assert guard.checked == 1


@pytest.mark.req("REQ-081")
async def test_req081_the_default_turn_has_no_per_call_cap_check() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    guard = BlockingGuard()
    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=guard,
        provider=provider(),
        checkpointer_factory=lambda _: _memory(),
    )
    assert factory is not None
    async with factory(CONTEXT) as turn:
        assert await ask(turn.graph, "Hi", "thread-5") == "Hello."

    assert guard.checked == 0
