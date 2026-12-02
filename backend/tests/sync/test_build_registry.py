import base64
import json
from typing import cast

import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.config import Settings
from aiad.knowledge.index_job import KIND as INDEX_UPDATE
from aiad.worker import build_registry

PRICES = {
    "chat-new": {"input_per_1m": 2, "output_per_1m": 10, "released": "2026-03-05"},
    "small-new": {"input_per_1m": 0.1, "output_per_1m": 0.4, "released": "2026-03-05"},
    "embed-old": {"input_per_1m": 0.02, "released": "2024-01-25"},
}
KEY = base64.b64encode(bytes(range(32))).decode()
ENGINE = cast(AsyncEngine, None)  # build_registry only stores the engine


def settings(**overrides: object) -> Settings:
    base = Settings(
        aiad_env="dev",
        credentials_encryption_key=SecretStr(KEY),
        ai_provider="openai",
        openai_base_url="https://example.invalid/v1",
        openai_api_key=SecretStr("test-key"),
        ai_chat_model="chat-new",
        ai_small_model="small-new",
        ai_embedding_model="embed-old",
        ai_price_table=json.dumps(PRICES),
    )
    return base.model_copy(update=overrides)


def test_build_registry_with_valid_ai_settings_returns_the_job_kinds() -> None:
    """[REQ-021] A valid setup builds every handler, including the index job."""
    registry = build_registry(ENGINE, settings())
    assert INDEX_UPDATE in registry


def test_build_registry_without_ai_provider_fails_fast() -> None:
    """[REQ-021] A worker without AI_PROVIDER stops at start-up."""
    with pytest.raises(ValueError, match="AI_PROVIDER"):
        build_registry(ENGINE, settings(ai_provider=None))


def test_build_registry_price_table_without_small_model_fails_fast() -> None:
    """[REQ-021] A price table without the small model stops the worker at start-up."""
    prices = {k: v for k, v in PRICES.items() if k != "small-new"}
    with pytest.raises(ValueError, match="small-new"):
        build_registry(ENGINE, settings(ai_price_table=json.dumps(prices)))
