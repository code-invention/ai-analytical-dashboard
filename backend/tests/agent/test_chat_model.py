"""ProviderChatModel over a fake ModelProvider (REQ-035, REQ-060)."""

import json
from collections.abc import AsyncIterator, Sequence
from decimal import Decimal
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool

from aiad.agent.chat_model import ProviderChatModel, to_wire
from aiad.ai_provider import ChatChunk, ChatResult, EmbedResult, ToolCall, Usage

USAGE = Usage(11, 7, Decimal("0.001"))


class FakeProvider:
    def __init__(self, *chunks: ChatChunk) -> None:
        self.chunks = chunks
        self.calls: list[tuple[list[Any], list[Any]]] = []

    async def chat(self, messages: Sequence[Any], tools: Sequence[Any] = ()) -> ChatResult:
        raise NotImplementedError

    async def chat_stream(
        self, messages: Sequence[Any], tools: Sequence[Any] = ()
    ) -> AsyncIterator[ChatChunk]:
        self.calls.append((list(messages), list(tools)))
        for chunk in self.chunks:
            yield chunk

    async def embed(self, texts: Sequence[str]) -> EmbedResult:
        raise NotImplementedError


@tool
def get_metric(name: str) -> str:
    """Return a metric."""
    return name


def chat_model(provider: FakeProvider) -> ProviderChatModel:
    return ProviderChatModel(provider=provider, model_name="synthetic-model")


@pytest.mark.req("REQ-035")
def test_req035_messages_become_openai_shaped_dicts() -> None:
    ai = AIMessage("", tool_calls=[{"name": "get_metric", "args": {"name": "x"}, "id": "c1"}])
    wire = [
        to_wire(m)
        for m in (SystemMessage("s"), HumanMessage("q"), ai, ToolMessage("42", tool_call_id="c1"))
    ]
    assert wire[0] == {"role": "system", "content": "s"}
    assert wire[1] == {"role": "user", "content": "q"}
    call = wire[2]["tool_calls"][0]
    assert (call["id"], call["type"], call["function"]["name"]) == ("c1", "function", "get_metric")
    assert json.loads(call["function"]["arguments"]) == {"name": "x"}
    assert wire[3] == {"role": "tool", "tool_call_id": "c1", "content": "42"}


@pytest.mark.req("REQ-035")
async def test_req035_text_streams_in_chunks_and_usage_is_on_the_message() -> None:
    provider = FakeProvider(ChatChunk(text="Hel"), ChatChunk(text="lo"), ChatChunk(usage=USAGE))
    model = chat_model(provider).bind_tools([get_metric])
    chunks = [c async for c in model.astream("Hi")]

    assert [c.content for c in chunks if c.content] == ["Hel", "lo"]
    assert provider.calls[0][1][0]["function"]["name"] == "get_metric"
    total = sum(chunks[1:], chunks[0])
    assert total.usage_metadata == {"input_tokens": 11, "output_tokens": 7, "total_tokens": 18}


@pytest.mark.req("REQ-035")
async def test_req035_a_tool_call_chunk_becomes_a_tool_call() -> None:
    call = ToolCall("c1", "get_metric", '{"name": "hours"}')
    provider = FakeProvider(ChatChunk(tool_calls=(call,)), ChatChunk(usage=USAGE))
    message = await chat_model(provider).ainvoke("Hours?")

    assert message.tool_calls[0]["name"] == "get_metric"
    assert message.tool_calls[0]["args"] == {"name": "hours"}
    assert message.usage_metadata is not None
    assert message.usage_metadata["total_tokens"] == 18


@pytest.mark.req("REQ-060")
def test_req060_the_model_name_is_in_the_invocation_params_for_pricing() -> None:
    assert chat_model(FakeProvider())._get_invocation_params()["model"] == "synthetic-model"


@pytest.mark.req("REQ-035")
async def test_req035_a_tool_call_with_bad_json_is_kept_as_invalid() -> None:
    call = ToolCall("c1", "get_metric", "not json")
    provider = FakeProvider(ChatChunk(tool_calls=(call,)), ChatChunk(usage=USAGE))
    message = await chat_model(provider).ainvoke("Hours?")

    assert message.tool_calls == []
    assert message.invalid_tool_calls[0]["name"] == "get_metric"


@pytest.mark.req("REQ-035")
def test_req035_llm_type_is_the_provider_name() -> None:
    model = ProviderChatModel(provider=FakeProvider(), model_name="m", provider_name="openai")
    assert model._llm_type == "openai"
