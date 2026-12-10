from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.admin.ai_caps import router as ai_caps_router
from aiad.admin.ai_usage import router as ai_usage_router
from aiad.admin.audit import router as audit_router
from aiad.admin.connectors import router as connectors_router
from aiad.admin.excluded_pages import router as excluded_pages_router
from aiad.admin.links import router as links_router
from aiad.admin.notion_oauth import router as notion_oauth_router
from aiad.admin.onboarding import router as onboarding_router
from aiad.admin.people import router as people_router
from aiad.admin.prebuilt_dashboards import router as prebuilt_dashboards_router
from aiad.admin.registry import router as registry_router
from aiad.admin.sync_overview import router as sync_runs_router
from aiad.agent.compose import build_turn_factory
from aiad.agent.fair_share import FairShareLimiter
from aiad.agent.guard import CapGuard, CapReachedError
from aiad.api.approvals import router as approvals_router
from aiad.api.chat import TurnFactory
from aiad.api.chat import router as chat_router
from aiad.api.clients import router as clients_router
from aiad.api.dashboards import router as dashboards_router
from aiad.api.freshness import router as freshness_router
from aiad.api.me import router as me_router
from aiad.api.metrics import router as metrics_router
from aiad.api.query import router as query_router
from aiad.api.risk import router as risk_router
from aiad.api.webhooks import router as webhooks_router
from aiad.api.widgets import problem_details_handler
from aiad.api.widgets import router as widgets_router
from aiad.auth.csrf import origin_of
from aiad.auth.guards import AccessDeniedError, require_admin, require_management, require_session
from aiad.auth.oidc import EntraOidc, OidcProvider
from aiad.auth.routes import router as auth_router
from aiad.auth.session import Lookup, SessionGuardMiddleware, lookup_session, problem
from aiad.config import Settings, get_settings
from aiad.health import create_probe_engine
from aiad.health import router as health_router
from aiad.logging import RequestIdMiddleware, configure_logging
from aiad.sync.credentials import parse_key
from aiad.sync.factories import FACTORIES, ConnectorFactory
from aiad.uploads.routes import router as uploads_router


def create_app(
    settings: Settings | None = None,
    engine: AsyncEngine | None = None,
    probe_engine: AsyncEngine | None = None,
    oidc: OidcProvider | None = None,
    session_lookup: Lookup | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    connector_factories: Mapping[str, ConnectorFactory] | None = None,
    chat_turns: TurnFactory | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    if settings.aiad_env != "dev" and not settings.credentials_encryption_key.get_secret_value():
        raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be set when AIAD_ENV is not dev")
    if settings.aiad_env != "dev" and not settings.session_secret.get_secret_value():
        raise ValueError("SESSION_SECRET must be set when AIAD_ENV is not dev")
    configure_logging(settings.log_level)
    engine = engine or create_async_engine(
        settings.database_url(),
        pool_size=settings.database_pool_size,
        pool_pre_ping=True,
    )

    probe_engine = probe_engine or create_probe_engine(settings.database_url())

    secret = settings.session_secret.get_secret_value()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        limit = settings.ai_provider_tpm_limit
        turns = chat_turns or build_turn_factory(
            settings,
            engine,
            cap_guard=app.state.cap_guard,
            fair_share=FairShareLimiter(limit) if limit else None,
        )
        if turns is not None:  # unset: the chat API answers 503
            app.state.chat_turns = turns
        yield
        await probe_engine.dispose()
        await engine.dispose()

    app = FastAPI(title="AIAD API", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.engine = engine
    app.state.probe_engine = probe_engine
    app.state.session_secret = secret
    if settings.webhooks_enabled:
        # Dev keeps the flag off, so the path stays an ordinary 404 (REQ-014).
        app.state.webhook_key = parse_key(settings.credentials_encryption_key.get_secret_value())
        app.include_router(webhooks_router)
    app.state.settings = settings
    app.state.connector_factories = dict(
        FACTORIES if connector_factories is None else connector_factories
    )
    app.state.budgets = {}
    app.state.cap_guard = CapGuard(engine)
    app.state.clock = clock
    app.state.oidc = oidc or EntraOidc(settings)
    app.add_middleware(
        SessionGuardMiddleware,
        lookup=session_lookup
        or (lambda h: lookup_session(engine, h, clock(), settings.session_idle_minutes)),
        csrf_secret=secret,
        allowed_origin=origin_of(settings.entra_redirect_uri),
    )
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(me_router, dependencies=[Depends(require_session)])
    app.include_router(connectors_router, dependencies=[Depends(require_admin)])
    app.include_router(notion_oauth_router, dependencies=[Depends(require_admin)])
    app.include_router(onboarding_router, dependencies=[Depends(require_admin)])
    app.include_router(sync_runs_router, dependencies=[Depends(require_admin)])
    app.include_router(excluded_pages_router, dependencies=[Depends(require_admin)])
    app.include_router(people_router, dependencies=[Depends(require_admin)])
    app.include_router(ai_caps_router, dependencies=[Depends(require_admin)])
    app.include_router(ai_usage_router, dependencies=[Depends(require_admin)])
    app.include_router(audit_router)
    app.include_router(links_router, dependencies=[Depends(require_admin)])
    app.include_router(registry_router, dependencies=[Depends(require_admin)])
    app.include_router(prebuilt_dashboards_router, dependencies=[Depends(require_admin)])
    app.include_router(widgets_router, dependencies=[Depends(require_management)])
    app.include_router(query_router, dependencies=[Depends(require_management)])
    app.include_router(clients_router, dependencies=[Depends(require_management)])
    app.include_router(risk_router, dependencies=[Depends(require_management)])
    app.include_router(uploads_router, dependencies=[Depends(require_management)])
    app.include_router(dashboards_router)  # per-route Management guard
    app.include_router(chat_router)  # per-route Management guard
    app.include_router(approvals_router)  # per-route Management guard
    app.include_router(freshness_router)  # per-route role guard: Admin or Management
    app.include_router(metrics_router)  # per-route role guards: Admin or Management read
    app.add_exception_handler(RequestValidationError, problem_details_handler)

    async def access_denied(request: Request, exc: Exception) -> Response:
        return problem(403, "Forbidden", str(exc), request.url.path)

    app.add_exception_handler(AccessDeniedError, access_denied)

    async def cap_reached(request: Request, exc: Exception) -> Response:
        return problem(429, "Monthly limit reached", str(exc), request.url.path)

    app.add_exception_handler(CapReachedError, cap_reached)
    return app
