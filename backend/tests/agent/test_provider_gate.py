"""The fair-share limiter in front of each provider call (REQ-081, AIAD-449)."""

import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.ext.asyncio import create_async_engine

from agent.test_compose import CONTEXT, StubGuard, _memory, configured, provider
from agent.test_graph import model
from aiad.agent.compose import build_turn_factory
from aiad.agent.fair_share import FairShareExceeded, FairShareLimiter
from aiad.agent.graph import ask, build_graph
from aiad.agent.provider_gate import (
    OUTPUT_ALLOWANCE_TOKENS,
    ProviderGate,
    estimate_tokens,
    retry_after_seconds,
)
from aiad.config import Settings


@pytest.mark.req("REQ-081")
def test_req081_the_estimate_is_prompt_chars_over_four_plus_the_output_allowance() -> None:
    estimate = estimate_tokens([HumanMessage("x" * 400)])
    assert estimate == 100 + 1 + OUTPUT_ALLOWANCE_TOKENS


@pytest.mark.req("REQ-081")
@pytest.mark.parametrize(("raw", "seconds"), [(0.2, 1), (0.0, 1), (1.0, 1), (1.01, 2), (59.5, 60)])
def test_req081_retry_after_rounds_up_to_whole_seconds_minimum_one(
    raw: float, seconds: int
) -> None:
    assert retry_after_seconds(FairShareExceeded("t", raw)) == seconds


@pytest.mark.req("REQ-081")
async def test_req081_an_estimate_above_the_limit_is_capped_and_warned_without_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    limiter = FairShareLimiter(500, clock=lambda: 0.0)
    gate = ProviderGate(limiter, "a")
    with caplog.at_level(logging.WARNING):
        await gate([HumanMessage("synthetic-question-text " * 500)])
    assert limiter._total == 500  # noqa: SLF001
    assert len(caplog.records) == 1
    assert "synthetic-question-text" not in caplog.text


@pytest.mark.req("REQ-081")
async def test_req081_a_refusal_stops_the_turn_before_the_provider_call() -> None:
    limiter = FairShareLimiter(4000, clock=lambda: 0.0)
    limiter.acquire("b", 1010)  # a second tenant is active
    limiter.acquire("a", 1010)
    m = model(AIMessage("never"))
    graph = build_graph(m, [], InMemorySaver(), before_provider=ProviderGate(limiter, "a"))
    with pytest.raises(FairShareExceeded):
        await ask(graph, "Hi", "t1")
    assert m.calls == 0


@pytest.mark.req("REQ-081")
async def test_req081_the_limiter_is_off_without_the_setting() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=StubGuard(None),
        provider=provider(),
        checkpointer_factory=lambda _: _memory(),
    )
    assert factory is not None
    assert configured().ai_provider_tpm_limit is None
    async with factory(CONTEXT) as turn:
        assert await ask(turn.graph, "Hi", "t2") == "Hello."


@pytest.mark.req("REQ-081")
async def test_req081_the_composed_turn_asks_the_limiter_for_each_provider_call() -> None:
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")
    limiter = FairShareLimiter(100_000, clock=lambda: 0.0)
    factory = build_turn_factory(
        configured(),
        engine,
        cap_guard=StubGuard(None),
        provider=provider(),
        checkpointer_factory=lambda _: _memory(),
        fair_share=limiter,
    )
    assert factory is not None
    async with factory(CONTEXT) as turn:
        await ask(turn.graph, "Hi", "t3")
    assert 0 < limiter._total < 100_000  # noqa: SLF001
    assert list(limiter._by_tenant) == ["tenant-one"]  # noqa: SLF001


@pytest.mark.req("REQ-081")
def test_req081_a_blank_or_unset_tpm_limit_is_off_and_a_number_turns_it_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AIAD_ENV", "dev")
    monkeypatch.setenv("AI_PROVIDER_TPM_LIMIT", "")
    assert Settings().ai_provider_tpm_limit is None
    monkeypatch.setenv("AI_PROVIDER_TPM_LIMIT", "90000")
    assert Settings().ai_provider_tpm_limit == 90000
