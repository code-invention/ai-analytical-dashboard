"""LangChain chat model over the provider-neutral ModelProvider (ADR-005, ADR-006).

The graph needs a `BaseChatModel`; the model layer speaks OpenAI-shaped dicts. This adapter
converts between them and streams, so the `token` events of the chat reach the user at once.
No prompt or answer text goes to a log or an exception.
"""

import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.messages.tool import tool_call_chunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import SkipValidation

from aiad.ai_provider import ModelProvider


def _text(content: Any) -> str:
    return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)


def to_wire(message: BaseMessage) -> dict[str, Any]:
    """One LangChain message as an OpenAI-shaped dict."""
    if isinstance(message, SystemMessage):
        return {"role": "system", "content": _text(message.content)}
    if isinstance(message, HumanMessage):
        return {"role": "user", "content": _text(message.content)}
    if isinstance(message, ToolMessage):
        return {
            "role": "tool",
            "tool_call_id": message.tool_call_id,
            "content": _text(message.content),
        }
    if isinstance(message, AIMessage):
        wire: dict[str, Any] = {"role": "assistant", "content": _text(message.content)}
        if message.tool_calls:
            wire["tool_calls"] = [
                {
                    "id": c["id"],
                    "type": "function",
                    "function": {"name": c["name"], "arguments": json.dumps(c["args"])},
                }
                for c in message.tool_calls
            ]
        return wire
    raise ValueError(f"unsupported message type: {type(message).__name__}")


class ProviderChatModel(BaseChatModel):
    provider: SkipValidation[ModelProvider]  # a Protocol: pydantic cannot isinstance-check it
    model_name: str
    provider_name: str = "provider"
    tools: list[dict[str, Any]] = []

    @property
    def _llm_type(self) -> str:
        return self.provider_name

    @property
    def _identifying_params(self) -> dict[str, Any]:
        # The audit callback reads the model name from here to price the call.
        return {"model": self.model_name}

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ProviderChatModel":
        return self.model_copy(update={"tools": [convert_to_openai_tool(t) for t in tools]})

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        wire = [to_wire(m) for m in messages]
        async for chunk in self.provider.chat_stream(wire, self.tools):
            message = AIMessageChunk(content=chunk.text)
            if chunk.tool_calls:
                message = AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        tool_call_chunk(name=c.name, args=c.arguments, id=c.id, index=i)
                        for i, c in enumerate(chunk.tool_calls)
                    ],
                )
            if chunk.usage:
                u = chunk.usage
                message = AIMessageChunk(
                    content="",
                    usage_metadata={
                        "input_tokens": u.input_tokens,
                        "output_tokens": u.output_tokens,
                        "total_tokens": u.input_tokens + u.output_tokens,
                    },
                )
            generation = ChatGenerationChunk(message=message)
            if run_manager and chunk.text:
                await run_manager.on_llm_new_token(chunk.text, chunk=generation)
            yield generation

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        merged: AIMessageChunk | None = None
        async for generation in self._astream(messages, stop, run_manager, **kwargs):
            merged = generation.message if merged is None else merged + generation.message  # type: ignore[assignment]
        message = AIMessage(content="") if merged is None else _as_message(merged)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise NotImplementedError("use the async interface")


def _as_message(chunk: AIMessageChunk) -> AIMessage:
    return AIMessage(
        content=chunk.content,
        tool_calls=chunk.tool_calls,
        invalid_tool_calls=chunk.invalid_tool_calls,
        usage_metadata=chunk.usage_metadata,
    )
