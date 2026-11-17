import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pydantic import SecretStr, ValidationError

from aiad.ai_provider import ModelProvider, PriceTable, build_provider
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
