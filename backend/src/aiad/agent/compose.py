"""Composition root of the agent: one builder for the API lifespan and the CLI (AIAD-301).

It joins the model, the checkpointer, the cap guard, the audit callback and the tools of one
turn. The tools take their scope from the `TenantContext`, never from the model.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langchain_core.tools import BaseTool
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.agent.chat_model import ProviderChatModel
from aiad.agent.checkpointer import open_checkpointer
from aiad.agent.graph import build_graph
from aiad.agent.guard import CapGuard
from aiad.agent.tools.get_metric import build_get_metric_tool
from aiad.agent.tools.resolve_entity import build_resolve_entity_tool
from aiad.agent.tools.run_curated_sql import build_run_curated_sql_tool
from aiad.agent.tools.search_knowledge import build_search_knowledge_tool
from aiad.ai_provider import ModelProvider, PriceTable, build_provider
from aiad.api.chat import Turn, TurnFactory
from aiad.audit.callback import AuditCallback
from aiad.audit.writer import AuditWriter
from aiad.config import Settings
from aiad.tenancy.context import TenantContext, tenant_session


def build_turn_factory(
    settings: Settings,
    engine: AsyncEngine,
    *,
    cap_guard: CapGuard,
    provider: ModelProvider | None = None,
) -> TurnFactory | None:
    """Return the factory of one turn, or None when AI_PROVIDER is not set (the API answers 503).

    A bad AI config raises here, so the API start fails and not the first question.
    """
    if settings.ai_provider is None:
        return None
    provider = provider or build_provider(settings)
    prices = PriceTable.parse(settings.ai_price_table)
    model = ProviderChatModel(provider=provider, model_name=settings.ai_chat_model)
    conninfo = (
        settings.database_url().set(drivername="postgresql").render_as_string(hide_password=False)
    )

    async def embed(text: str) -> list[float]:
        return list((await provider.embed([text])).vectors[0])

    def tools_for(context: TenantContext) -> list[BaseTool]:
        def open_session():  # type: ignore[no-untyped-def]
            return tenant_session(engine, context)

        tools = [
            build_get_metric_tool(open_session, context.tenant_id),
            build_run_curated_sql_tool(
                engine,
                context,
                timeout_ms=settings.ai_sql_timeout_ms,
                row_cap=settings.ai_sql_row_cap,
            ),
            build_search_knowledge_tool(open_session, embed),
            build_resolve_entity_tool(open_session),
        ]
        # AIAD-301 part B: add the live lookup tools (Jira, TeamOS) here, with their credential
        # path. AIAD-167 adds build_moco_hubspot_tools. AIAD-302 binds propose_widget.
        return tools

    @asynccontextmanager
    async def factory(context: TenantContext) -> AsyncIterator[Turn]:
        async with open_checkpointer(conninfo, context.tenant_id, context.user_id) as saver:
            graph = build_graph(
                model,
                tools_for(context),
                saver,
                max_tool_calls=settings.ai_max_tool_calls,
                guard_check=cap_guard.guard_check(context),
            )
            audit = AuditCallback(
                AuditWriter(engine), prices.cost_usd, context.tenant_id, context.user_id
            )
            yield Turn(graph, (audit,))

    return factory
