import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import httpx2
import openai
import pytest
import respx
from pydantic import SecretStr, ValidationError

from aiad.ai_provider import ModelProvider, ModelProviderError, PriceTable, build_provider
from aiad.ai_provider.base import _wrap
from aiad.config import Settings

PRICES = json.dumps(
    {
        "chat-new": {"input_per_1m": 2, "output_per_1m": 10, "released": "2026-03-05"},
        "embed-old": {"input_per_1m": 0.02, "released": "2024-01-25"},
    }
)
BASE = "https://example.invalid/v1"
AZURE = "https://example.invalid"
MSGS = [{"role": "user", "content": "synthetic question"}]


def _settings(provider: str) -> Settings:
    return Settings(
        aiad_env="dev",
        ai_provider=provider,
        openai_base_url=BASE,
        openai_api_key=SecretStr("test-key"),
        azure_openai_endpoint=AZURE,
        azure_openai_api_version="2024-10-21",
        azure_openai_api_key=SecretStr("test-key"),
        ai_chat_model="chat-new",
        ai_small_model="chat-new",
        ai_embedding_model="embed-old",
        ai_price_table=PRICES,
    )


@pytest.fixture(params=["openai", "azure_openai"])
def adapter(request: pytest.FixtureRequest) -> tuple[ModelProvider, str]:
    provider: str = request.param
    prefix = BASE if provider == "openai" else f"{AZURE}/openai/deployments"
    # respx patches httpx; the SDK's default client does not use it.
    return build_provider(_settings(provider), httpx.AsyncClient()), prefix


def _route(router: respx.MockRouter, prefix: str, path: str, model: str) -> respx.Route:
    url = f"{prefix}/{path}" if prefix == BASE else f"{prefix}/{model}/{path}"
    return router.post(url)


def _chat_body() -> dict[str, Any]:
    return {
        "id": "c1",
        "object": "chat.completion",
        "created": 0,
        "model": "chat-new",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "hello"},
            }
        ],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500},
    }


@pytest.mark.req("REQ-079")
@pytest.mark.req("REQ-059")
async def test_req079_chat_sends_store_false_and_returns_usage_and_cost(
    adapter: tuple[ModelProvider, str],
) -> None:
    provider, prefix = adapter
    with respx.mock() as router:
        route = _route(router, prefix, "chat/completions", "chat-new").mock(
            return_value=httpx.Response(200, json=_chat_body())
        )
        result = await provider.chat(MSGS)
    sent = json.loads(route.calls.last.request.content)
    assert sent["store"] is False
    assert result.text == "hello"
    assert (result.usage.input_tokens, result.usage.output_tokens) == (1000, 500)
    # (1000 * 2 + 500 * 10) / 1M * 1.1
    assert result.usage.cost_usd == Decimal("0.0077")


@pytest.mark.req("REQ-079")
async def test_req079_chat_returns_tool_calls(adapter: tuple[ModelProvider, str]) -> None:
    provider, prefix = adapter
    body = _chat_body()
    body["choices"][0]["message"] = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {"id": "t1", "type": "function", "function": {"name": "get_metric", "arguments": "{}"}}
        ],
    }
    with respx.mock() as router:
        route = _route(router, prefix, "chat/completions", "chat-new").mock(
            return_value=httpx.Response(200, json=body)
        )
        result = await provider.chat(MSGS, tools=[{"type": "function", "function": {"name": "x"}}])
    assert json.loads(route.calls.last.request.content)["store"] is False
    assert [(c.id, c.name) for c in result.tool_calls] == [("t1", "get_metric")]


@pytest.mark.req("REQ-079")
async def test_req079_chat_stream_sends_store_false_and_ends_with_usage(
    adapter: tuple[ModelProvider, str],
) -> None:
    provider, prefix = adapter

    def event(delta: dict[str, str], usage: dict[str, int] | None = None) -> str:
        chunk = {
            "id": "c1",
            "object": "chat.completion.chunk",
            "created": 0,
            "model": "chat-new",
            "choices": [{"index": 0, "delta": delta, "finish_reason": None}] if delta else [],
            "usage": usage,
        }
        return f"data: {json.dumps(chunk)}\n\n"

    sse = (
        event({"content": "he"})
        + event({"content": "llo"})
        + event({}, {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500})
        + "data: [DONE]\n\n"
    )
    with respx.mock() as router:
        route = _route(router, prefix, "chat/completions", "chat-new").mock(
            return_value=httpx.Response(
                200, content=sse.encode(), headers={"content-type": "text/event-stream"}
            )
        )
        chunks = [c async for c in provider.chat_stream(MSGS)]
    sent = json.loads(route.calls.last.request.content)
    assert sent["store"] is False
    assert sent["stream"] is True
    assert "".join(c.text for c in chunks) == "hello"
    final = chunks[-1].usage
    assert final is not None
    assert final.cost_usd == Decimal("0.0077")


@pytest.mark.req("REQ-079")
@pytest.mark.req("REQ-059")
async def test_req079_embed_sends_store_false_and_returns_usage_and_cost(
    adapter: tuple[ModelProvider, str],
) -> None:
    provider, prefix = adapter
    body = {
        "object": "list",
        "model": "embed-old",
        "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}],
        "usage": {"prompt_tokens": 1_000_000, "total_tokens": 1_000_000},
    }
    with respx.mock() as router:
        route = _route(router, prefix, "embeddings", "embed-old").mock(
            return_value=httpx.Response(200, json=body)
        )
        result = await provider.embed(["synthetic text"])
    assert json.loads(route.calls.last.request.content)["store"] is False
    assert result.vectors == ((0.1, 0.2),)
    assert result.usage.input_tokens == 1_000_000
    assert result.usage.cost_usd == Decimal("0.02")  # old model: global rate


@pytest.mark.req("REQ-059")
def test_req059_uplift_applies_only_to_models_released_from_2026_03_05() -> None:
    table = PriceTable.parse(PRICES)
    assert table.cost_usd("chat-new", 1_000_000, 0) == Decimal("2.2")
    assert table.cost_usd("embed-old", 1_000_000, 0) == Decimal("0.02")


@pytest.mark.req("REQ-059")
def test_req059_unknown_model_fails_and_table_loads_from_file(tmp_path: Path) -> None:
    f = tmp_path / "prices.json"
    f.write_text(PRICES, encoding="utf-8")
    table = PriceTable.parse(str(f))
    assert table.cost_usd("embed-old", 1_000_000, 0) == Decimal("0.02")
    with pytest.raises(KeyError, match="AI_PRICE_TABLE"):
        table.cost_usd("other", 1, 1)


@pytest.mark.req("REQ-079")
def test_req079_missing_openai_base_url_fails_fast() -> None:
    with pytest.raises(ValidationError, match="OPENAI_BASE_URL"):
        Settings(aiad_env="dev", ai_provider="openai")
    with pytest.raises(ValidationError, match="AZURE_OPENAI_ENDPOINT"):
        Settings(aiad_env="dev", ai_provider="azure_openai")


@pytest.mark.req("REQ-079")
def test_req079_no_host_is_hard_coded_in_the_package() -> None:
    src = Path(__file__).parents[2] / "src" / "aiad" / "ai_provider"
    files = list(src.glob("*.py"))
    assert files
    for f in files:
        assert "api.openai.com" not in f.read_text(encoding="utf-8"), f.name


@pytest.mark.req("REQ-079")
def test_req079_unset_provider_is_rejected() -> None:
    with pytest.raises(ValueError, match="AI_PROVIDER"):
        build_provider(Settings(aiad_env="dev"))


def _sse(*chunks: dict[str, Any]) -> httpx.Response:
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})


def _chunk(delta: dict[str, Any] | None, usage: dict[str, int] | None = None) -> dict[str, Any]:
    return {
        "id": "c1",
        "object": "chat.completion.chunk",
        "created": 0,
        "model": "chat-new",
        "choices": [{"index": 0, "delta": delta, "finish_reason": None}] if delta else [],
        "usage": usage,
    }


_USAGE = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


@pytest.mark.req("REQ-079")
async def test_req079_chat_stream_assembles_streamed_tool_calls(
    adapter: tuple[ModelProvider, str],
) -> None:
    provider, prefix = adapter

    def frag(index: int, **fn: str) -> dict[str, Any]:
        call: dict[str, Any] = {"index": index, "function": fn}
        if "name" in fn:
            call["id"] = f"t{index}"
            call["type"] = "function"
        return {"tool_calls": [call]}

    response = _sse(
        _chunk(frag(0, name="get_metric", arguments='{"a"')),
        _chunk(frag(0, arguments=": 1}")),
        _chunk(frag(1, name="other", arguments="{}")),
        _chunk(None, _USAGE),
    )
    with respx.mock() as router:
        _route(router, prefix, "chat/completions", "chat-new").mock(return_value=response)
        chunks = [c async for c in provider.chat_stream(MSGS)]
    calls = [tc for c in chunks for tc in c.tool_calls]
    assert [(c.id, c.name, c.arguments) for c in calls] == [
        ("t0", "get_metric", '{"a": 1}'),
        ("t1", "other", "{}"),
    ]
    assert chunks[-1].usage is not None


@pytest.mark.req("REQ-079")
async def test_req079_provider_errors_do_not_leak_sdk_types(
    adapter: tuple[ModelProvider, str],
) -> None:
    provider, prefix = adapter
    limited = httpx.Response(
        429, json={"error": {"message": "slow down"}}, headers={"retry-after": "0"}
    )
    with respx.mock() as router:
        _route(router, prefix, "chat/completions", "chat-new").mock(return_value=limited)
        _route(router, prefix, "embeddings", "embed-old").mock(return_value=limited)
        with pytest.raises(ModelProviderError) as chat_err:
            await provider.chat(MSGS)
        with pytest.raises(ModelProviderError):
            [c async for c in provider.chat_stream(MSGS)]
        with pytest.raises(ModelProviderError):
            await provider.embed(["x"])
    assert chat_err.value.status_code == 429
    assert "slow down" not in str(chat_err.value)


@pytest.mark.req("REQ-059")
async def test_req059_missing_usage_is_an_error(adapter: tuple[ModelProvider, str]) -> None:
    provider, prefix = adapter
    body = _chat_body()
    del body["usage"]
    with respx.mock() as router:
        _route(router, prefix, "chat/completions", "chat-new").mock(
            side_effect=[
                httpx.Response(200, json=body),
                _sse(_chunk({"content": "hi"})),
                _sse(_chunk({"content": "hi"})),
            ]
        )
        with pytest.raises(ModelProviderError, match="no usage"):
            await provider.chat(MSGS)
        with pytest.raises(ModelProviderError, match="no usage"):
            [c async for c in provider.chat_stream(MSGS)]


@pytest.mark.req("REQ-059")
async def test_req059_embed_without_usage_is_an_error(adapter: tuple[ModelProvider, str]) -> None:
    provider, prefix = adapter
    body = {
        "object": "list",
        "model": "embed-old",
        "data": [{"object": "embedding", "index": 0, "embedding": [0.1]}],
    }
    with respx.mock() as router:
        _route(router, prefix, "embeddings", "embed-old").mock(
            return_value=httpx.Response(200, json=body)
        )
        with pytest.raises(ModelProviderError, match="no usage"):
            await provider.embed(["x"])


@pytest.mark.req("REQ-059")
def test_req059_model_missing_from_price_table_fails_at_build() -> None:
    for field in ("ai_chat_model", "ai_small_model", "ai_embedding_model"):
        settings = _settings("openai").model_copy(update={field: "unpriced"})
        with pytest.raises(ValueError, match="unpriced"):
            build_provider(settings)


@pytest.mark.req("REQ-079")
@pytest.mark.parametrize(
    ("provider", "missing"),
    [
        ("openai", "openai_api_key"),
        ("openai", "ai_chat_model"),
        ("openai", "ai_embedding_model"),
        ("azure_openai", "azure_openai_api_key"),
        ("azure_openai", "azure_openai_api_version"),
        ("azure_openai", "ai_chat_model"),
    ],
)
def test_req079_empty_required_settings_fail_fast(provider: str, missing: str) -> None:
    values = _settings(provider).model_dump()
    values[missing] = ""
    with pytest.raises(ValidationError, match=missing.upper()):
        Settings.model_validate({**values, "openai_api_key": values["openai_api_key"] or ""})


@pytest.mark.req("REQ-079")
def test_req079_endpoints_must_use_https() -> None:
    with pytest.raises(ValidationError, match="https://"):
        Settings.model_validate({**_settings("openai").model_dump(), "openai_base_url": "http://x"})
    with pytest.raises(ValidationError, match="https://"):
        Settings.model_validate(
            {**_settings("azure_openai").model_dump(), "azure_openai_endpoint": "http://x"}
        )


@pytest.mark.req("REQ-041")
def test_req041_wrap_keeps_the_sdk_type_and_the_status() -> None:
    # The openai SDK types its response with its own HTTP client package.
    request = httpx2.Request("POST", "https://provider.invalid/v1/chat")
    response = httpx2.Response(429, request=request)
    error = _wrap(openai.RateLimitError("secret prompt text", response=response, body=None))
    assert (error.error_type, error.status_code) == ("RateLimitError", 429)
    assert "secret prompt text" not in str(error)
