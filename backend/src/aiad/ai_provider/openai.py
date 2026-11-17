from typing import Any

from openai import AsyncOpenAI

from aiad.ai_provider.base import SdkProvider
from aiad.ai_provider.pricing import PriceTable
from aiad.config import Settings


def build_openai(
    settings: Settings,
    prices: PriceTable,
    http_client: Any = None,  # httpx client; a test seam
) -> SdkProvider:
    # The host comes from OPENAI_BASE_URL only (EU project endpoint, ADR-005 amendment).
    client = AsyncOpenAI(
        http_client=http_client,
        api_key=settings.openai_api_key.get_secret_value(),
        base_url=settings.openai_base_url,
        project=settings.openai_project_id or None,
    )
    return SdkProvider(client, settings.ai_chat_model, settings.ai_embedding_model, prices)
