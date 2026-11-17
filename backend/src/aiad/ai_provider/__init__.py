from typing import Any

from aiad.ai_provider.azure import build_azure
from aiad.ai_provider.base import (
    ChatChunk,
    ChatResult,
    EmbedResult,
    ModelProvider,
    ToolCall,
    Usage,
)
from aiad.ai_provider.openai import build_openai
from aiad.ai_provider.pricing import PriceTable
from aiad.config import Settings


def build_provider(settings: Settings, http_client: Any = None) -> ModelProvider:
    """Pick the adapter named by AI_PROVIDER. `http_client` is a test seam."""
    prices = PriceTable.parse(settings.ai_price_table)
    if settings.ai_provider == "openai":
        return build_openai(settings, prices, http_client)
    if settings.ai_provider == "azure_openai":
        return build_azure(settings, prices, http_client)
    raise ValueError("AI_PROVIDER must be 'openai' or 'azure_openai'")


__all__ = [
    "ChatChunk",
    "ChatResult",
    "EmbedResult",
    "ModelProvider",
    "PriceTable",
    "ToolCall",
    "Usage",
    "build_provider",
]
