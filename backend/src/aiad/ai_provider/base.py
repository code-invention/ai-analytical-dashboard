"""Provider-neutral model layer. Callers never see an SDK type."""

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from openai import APIError, AsyncOpenAI

from aiad.ai_provider.pricing import PriceTable

Message = Mapping[str, Any]
Tool = Mapping[str, Any]


class ModelProviderError(Exception):
    """Any failure of a provider call. Carries no prompt or response text."""

    def __init__(
        self, message: str, status_code: int | None = None, error_type: str | None = None
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type  # the SDK class name, for example RateLimitError

    def log_detail(self) -> str:
        """The SDK class name and the HTTP status for a log line; never the message text."""
        status = "-" if self.status_code is None else str(self.status_code)
        return f"{self.error_type or '-'} {status}"


def _wrap(err: APIError) -> ModelProviderError:
    return ModelProviderError(
        f"model provider call failed: {type(err).__name__}",
        getattr(err, "status_code", None),
        type(err).__name__,
    )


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
    tool_calls: tuple[ToolCall, ...] = ()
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

    def _usage(self, model: str, input_tokens: int | None, output_tokens: int | None) -> Usage:
        # Spend caps depend on usage; a reply without it is an error, not zero tokens.
        if input_tokens is None or output_tokens is None:
            raise ModelProviderError("model provider returned no usage")
        cost = self._prices.cost_usd(model, input_tokens, output_tokens)
        return Usage(input_tokens, output_tokens, cost)

    async def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> ChatResult:
        # store=False: the provider must not keep AIAD prompts (REQ-079, ADR-005).
        try:
            resp = await self._client.chat.completions.create(
                model=self._chat_model,
                messages=_wire(messages),
                **_tools_arg(tools),
                store=False,
            )
        except APIError as err:
            raise _wrap(err) from err
        msg = resp.choices[0].message
        calls = tuple(
            ToolCall(c.id, c.function.name, c.function.arguments)
            for c in msg.tool_calls or []
            if c.type == "function"
        )
        u = resp.usage
        usage = self._usage(
            self._chat_model, u.prompt_tokens if u else None, u.completion_tokens if u else None
        )
        return ChatResult(msg.content or "", calls, usage)

    async def chat_stream(
        self, messages: Sequence[Message], tools: Sequence[Tool] = ()
    ) -> AsyncIterator[ChatChunk]:
        """Yield text deltas, then one chunk with the tool calls (if any), then the usage chunk."""
        partial: dict[int, list[str]] = {}  # index -> [id, name, arguments]
        usage: Usage | None = None
        try:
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
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    yield ChatChunk(text=delta.content)
                for frag in delta.tool_calls or []:
                    slot = partial.setdefault(frag.index, ["", "", ""])
                    fn = frag.function
                    slot[0] += frag.id or ""
                    slot[1] += (fn.name if fn else None) or ""
                    slot[2] += (fn.arguments if fn else None) or ""
        except APIError as err:
            raise _wrap(err) from err
        if usage is None:
            raise ModelProviderError("model provider returned no usage")
        if partial:
            yield ChatChunk(tool_calls=tuple(ToolCall(*partial[i]) for i in sorted(partial)))
        yield ChatChunk(usage=usage)

    async def embed(self, texts: Sequence[str]) -> EmbedResult:
        # The embeddings endpoint stores nothing; the flag is sent anyway so every call carries it.
        try:
            resp = await self._client.embeddings.create(
                model=self._embedding_model,
                input=list(texts),
                extra_body={"store": False},
            )
        except APIError as err:
            raise _wrap(err) from err
        u = resp.usage
        vectors = tuple(tuple(d.embedding) for d in resp.data)
        usage = self._usage(self._embedding_model, u.prompt_tokens if u else None, 0)
        return EmbedResult(vectors, usage)
