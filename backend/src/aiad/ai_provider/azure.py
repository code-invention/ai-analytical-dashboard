from typing import Any

from openai import AsyncAzureOpenAI

from aiad.ai_provider.base import SdkProvider
from aiad.ai_provider.pricing import PriceTable
from aiad.config import Settings


def build_azure(
    settings: Settings,
    prices: PriceTable,
    http_client: Any = None,  # httpx client; a test seam
) -> SdkProvider:
    # On Azure, the model names are deployment names.
    client = AsyncAzureOpenAI(
        http_client=http_client,
        api_key=settings.azure_openai_api_key.get_secret_value(),
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    return SdkProvider(client, settings.ai_chat_model, settings.ai_embedding_model, prices)
