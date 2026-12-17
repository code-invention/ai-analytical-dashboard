import base64
import json
from collections.abc import Callable
from typing import cast

import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.agent.resume import KIND as AGENT_RESUME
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
    assert "dashboards.seed" in registry  # REQ-094
    assert "jira.report_accounts" in registry  # REQ-097


def test_build_registry_without_ai_provider_fails_fast() -> None:
    """[REQ-021] A worker without AI_PROVIDER stops at start-up."""
    with pytest.raises(ValueError, match="AI_PROVIDER"):
        build_registry(ENGINE, settings(ai_provider=None))


def test_build_registry_price_table_without_small_model_fails_fast() -> None:
    """[REQ-021] A price table without the small model stops the worker at start-up."""
    prices = {k: v for k, v in PRICES.items() if k != "small-new"}
    with pytest.raises(ValueError, match="small-new"):
        build_registry(ENGINE, settings(ai_price_table=json.dumps(prices)))


@pytest.mark.req("REQ-067")
def test_req067_only_the_resume_handler_gets_the_app_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """[REQ-067] The aiad_app engine reaches no handler but agent.resume."""
    import aiad.worker as worker

    sentinel = cast(AsyncEngine, object())
    received: dict[str, tuple[object, ...]] = {}

    def recorder(name: str) -> Callable[..., Callable[..., None]]:
        def make(*args: object, **kwargs: object) -> Callable[..., None]:
            received[name] = (*args, *kwargs.values())
            return lambda *_: None

        return make

    for factory in (
        "make_index_handler",
        "make_link_handler",
        "make_backfill_handler",
        "make_incremental_handler",
        "make_reconcile_handler",
        "make_resume_handler",
    ):
        monkeypatch.setattr(worker, factory, recorder(factory))
    monkeypatch.setattr(worker, "make_open_connector", lambda *_: None)
    monkeypatch.setattr(worker, "make_open_fetcher", lambda *_: None)
    monkeypatch.setattr(worker, "build_provider", lambda *_: None)

    registry = build_registry(ENGINE, settings(), app_engine=sentinel)
    assert AGENT_RESUME in registry
    assert [k for k, v in received.items() if any(a is sentinel for a in v)] == [
        "make_resume_handler"
    ]
    assert AGENT_RESUME not in build_registry(ENGINE, settings())


@pytest.mark.req("REQ-009")
def test_req_009_reconcile_handler_gets_the_delete_threshold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import aiad.worker as worker

    seen: list[object] = []

    def recorder(*args: object, **kwargs: object) -> Callable[..., None]:
        seen.extend(args)
        return lambda *_: None

    monkeypatch.setattr(worker, "make_reconcile_handler", recorder)
    monkeypatch.setattr(worker, "make_open_connector", lambda *_: None)
    monkeypatch.setattr(worker, "make_open_fetcher", lambda *_: None)
    monkeypatch.setattr(worker, "build_provider", lambda *_: None)
    for factory in ("make_index_handler", "make_link_handler", "make_backfill_handler"):
        monkeypatch.setattr(worker, factory, lambda *_: lambda *__: None)
    monkeypatch.setattr(worker, "make_incremental_handler", lambda *_: lambda *__: None)
    build_registry(ENGINE, settings(reconcile_max_delete_percent=35))
    assert seen[-1] == 35
