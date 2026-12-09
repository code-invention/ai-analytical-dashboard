"""Composition root of the agent: one builder for the API lifespan and the CLI (AIAD-301).

It joins the model, the checkpointer, the cap guard, the audit callback and the tools of one
turn. The tools take their scope from the `TenantContext`, never from the model.
"""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any
from uuid import UUID

from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.agent.chat_model import ProviderChatModel
from aiad.agent.checkpointer import open_checkpointer
from aiad.agent.fair_share import FairShareLimiter
from aiad.agent.graph import build_graph
from aiad.agent.guard import CapGuard
from aiad.agent.provider_gate import ProviderGate
from aiad.agent.tools.get_metric import build_get_metric_tool
from aiad.agent.tools.live_lookup import (
    ConnectorLiveSource,
    build_live_lookup_tools,
    build_moco_hubspot_tools,
)
from aiad.agent.tools.propose_widget import make_propose_widget
from aiad.agent.tools.query_dataset import build_query_dataset_tool
from aiad.agent.tools.resolve_entity import build_resolve_entity_tool
from aiad.agent.tools.run_curated_sql import build_run_curated_sql_tool
from aiad.agent.tools.search_knowledge import build_search_knowledge_tool
from aiad.ai_provider import ModelProvider, PriceTable, build_provider
from aiad.api.chat import Turn, TurnFactory
from aiad.audit.callback import AuditCallback
from aiad.audit.writer import AuditWriter
from aiad.config import Settings
from aiad.dashboards import service as dashboards
from aiad.sync.backfill import OpenConnector
from aiad.sync.factories import make_agent_open_connector
from aiad.tenancy.context import TenantContext, tenant_session

# Opens the saver of one turn. The default is Postgres; `aiad eval` passes an in-memory saver, so
# no eval thread reaches agent.checkpoints.
CheckpointerFactory = Callable[
    [TenantContext], AbstractAsyncContextManager[BaseCheckpointSaver[Any]]
]


def build_turn_factory(
    settings: Settings,
    engine: AsyncEngine,
    *,
    cap_guard: CapGuard,
    provider: ModelProvider | None = None,
    checkpointer_factory: CheckpointerFactory | None = None,
    open_connector: Callable[[TenantContext], OpenConnector] | None = None,
    fair_share: FairShareLimiter | None = None,
) -> TurnFactory | None:
    """Return the factory of one turn, or None when AI_PROVIDER is not set (the API answers 503).

    A bad AI config raises here, so the API start fails and not the first question.
    `fair_share` is the limiter of the api process; the worker passes none (REQ-081).
    """
    if settings.ai_provider is None:
        return None
    provider = provider or build_provider(settings)
    prices = PriceTable.parse(settings.ai_price_table)
    model = ProviderChatModel(
        provider=provider, model_name=settings.ai_chat_model, provider_name=settings.ai_provider
    )
    conninfo = (
        settings.database_url().set(drivername="postgresql").render_as_string(hide_password=False)
    )

    def open_postgres(
        context: TenantContext,
    ) -> AbstractAsyncContextManager[BaseCheckpointSaver[Any]]:
        return open_checkpointer(conninfo, context.tenant_id, context.user_id)

    open_saver = checkpointer_factory or open_postgres
    bind_connector = open_connector or make_agent_open_connector(engine, settings)

    async def embed(text: str) -> list[float]:
        return list((await provider.embed([text])).vectors[0])

    def tools_for(context: TenantContext, dashboard_id: UUID | None) -> list[BaseTool]:
        def open_session() -> AbstractAsyncContextManager[AsyncSession]:
            return tenant_session(engine, context)

        tools = [
            build_get_metric_tool(open_session, context.tenant_id),
            build_run_curated_sql_tool(
                engine,
                context,
                timeout_ms=settings.ai_sql_timeout_ms,
                row_cap=settings.ai_sql_row_cap,
            ),
            build_query_dataset_tool(open_session, context.tenant_id),
            build_search_knowledge_tool(open_session, embed),
            build_resolve_entity_tool(open_session),
        ]
        # The credential comes through app.agent_source_credential (AIAD-304); a failure of any
        # lookup gives the model "The source is not available." and the turn goes on.
        opener = bind_connector(context)

        def source(name: str) -> ConnectorLiveSource:
            return ConnectorLiveSource(opener, context.tenant_id, name)

        tools += build_live_lookup_tools(source("jira"), source("notion"))
        tools += build_moco_hubspot_tools(source("moco"), source("hubspot"))
        if dashboard_id is not None:

            async def load_current(widget_id: str) -> dict[str, Any] | None:
                try:
                    widget = UUID(widget_id)
                except ValueError:
                    return None
                async with open_session() as session:
                    row = (
                        await session.execute(
                            text(
                                "SELECT id, spec, x, y, created_by FROM app.widget"
                                " WHERE dashboard_id = :d AND id = :w"
                            ),
                            {"d": dashboard_id, "w": widget},
                        )
                    ).one_or_none()
                return None if row is None else dashboards._widget_json(row)  # noqa: SLF001

            tools.append(
                make_propose_widget(
                    user_id=context.user_id,
                    dashboard_id=str(dashboard_id),
                    load_current=load_current,
                )
            )
        return tools

    @asynccontextmanager
    async def factory(
        context: TenantContext,
        *,
        dashboard_id: UUID | None = None,
        cap_each_model_call: bool = False,
    ) -> AsyncIterator[Turn]:
        async def check_cap() -> None:
            await cap_guard.ensure_under_cap(context)

        async with open_saver(context) as saver:
            graph = build_graph(
                model,
                tools_for(context, dashboard_id),
                saver,
                max_tool_calls=settings.ai_max_tool_calls,
                guard_check=cap_guard.guard_check(context),
                before_model=check_cap if cap_each_model_call else None,
                before_provider=(
                    ProviderGate(fair_share, str(context.tenant_id)) if fair_share else None
                ),
            )
            audit = AuditCallback(
                AuditWriter(engine), prices.cost_usd, context.tenant_id, context.user_id
            )
            yield Turn(graph, (audit,))

    return factory
