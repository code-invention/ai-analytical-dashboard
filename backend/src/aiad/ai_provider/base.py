"""Provider-neutral model layer. Callers never see an SDK type."""

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from openai import AsyncOpenAI

from aiad.ai_provider.pricing import PriceTable

Message = Mapping[str, Any]
Tool = Mapping[str, Any]


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ChatResult:
    text: str
    tool_calls: tuple[ToolCall, ...]
    usage: Usage


@dataclass(frozen=True)
class ChatChunk:
    """One stream event: a text delta, or the final chunk that carries usage."""

    text: str = ""
    usage: Usage | None = None


@dataclass(frozen=True)
class EmbedResult:
    vectors: tuple[tuple[float, ...], ...]
    usage: Usage


class ModelProvider(Protocol):
    async def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> ChatResult: ...

    def chat_stream(
        self, messages: Sequence[Message], tools: Sequence[Tool] = ()
    ) -> AsyncIterator[ChatChunk]: ...

    async def embed(self, texts: Sequence[str]) -> EmbedResult: ...


def _wire(items: Sequence[Mapping[str, Any]]) -> Any:
    # Plain dicts go straight to the SDK; its TypedDict params are not worth mirroring here.
    return list(items)


def _tools_arg(tools: Sequence[Tool]) -> dict[str, Any]:
    return {"tools": _wire(tools)} if tools else {}


class SdkProvider:
    """Shared adapter logic; the `openai` and `azure_openai` adapters only build the client."""

    def __init__(
        self, client: AsyncOpenAI, chat_model: str, embedding_model: str, prices: PriceTable
    ) -> None:
        self._client = client
        self._chat_model = chat_model
        self._embedding_model = embedding_model
        self._prices = prices

    def _usage(self, model: str, input_tokens: int, output_tokens: int) -> Usage:
        cost = self._prices.cost_usd(model, input_tokens, output_tokens)
        return Usage(input_tokens, output_tokens, cost)

    async def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> ChatResult:
        # store=False: the provider must not keep AIAD prompts (REQ-079, ADR-005).
        resp = await self._client.chat.completions.create(
            model=self._chat_model,
            messages=_wire(messages),
            **_tools_arg(tools),
            store=False,
        )
        msg = resp.choices[0].message
        calls = tuple(
            ToolCall(c.id, c.function.name, c.function.arguments)
            for c in msg.tool_calls or []
            if c.type == "function"
        )
        u = resp.usage
        usage = self._usage(
            self._chat_model, u.prompt_tokens if u else 0, u.completion_tokens if u else 0
        )
        return ChatResult(msg.content or "", calls, usage)

    async def chat_stream(
        self, messages: Sequence[Message], tools: Sequence[Tool] = ()
    ) -> AsyncIterator[ChatChunk]:
        stream = await self._client.chat.completions.create(
            model=self._chat_model,
            messages=_wire(messages),
            **_tools_arg(tools),
            store=False,
            stream=True,
            stream_options={"include_usage": True},
        )
        async for chunk in stream:
            if chunk.usage:
                u = chunk.usage
                usage = self._usage(self._chat_model, u.prompt_tokens, u.completion_tokens)
                yield ChatChunk(usage=usage)
            elif chunk.choices and chunk.choices[0].delta.content:
                yield ChatChunk(text=chunk.choices[0].delta.content)

    async def embed(self, texts: Sequence[str]) -> EmbedResult:
        # The embeddings endpoint stores nothing; the flag is sent anyway so every call carries it.
        resp = await self._client.embeddings.create(
            model=self._embedding_model,
            input=list(texts),
            extra_body={"store": False},
        )
        vectors = tuple(tuple(d.embedding) for d in resp.data)
        return EmbedResult(vectors, self._usage(self._embedding_model, resp.usage.prompt_tokens, 0))
