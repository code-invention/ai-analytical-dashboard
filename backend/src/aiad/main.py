from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.api.me import router as me_router
from aiad.api.widgets import problem_details_handler
from aiad.api.widgets import router as widgets_router
from aiad.auth.oidc import EntraOidc, OidcProvider
from aiad.auth.routes import router as auth_router
from aiad.auth.session import Lookup, SessionGuardMiddleware, lookup_session
from aiad.config import Settings, get_settings
from aiad.health import create_probe_engine
from aiad.health import router as health_router
from aiad.logging import RequestIdMiddleware, configure_logging


def create_app(
    settings: Settings | None = None,
    engine: AsyncEngine | None = None,
    probe_engine: AsyncEngine | None = None,
    oidc: OidcProvider | None = None,
    session_lookup: Lookup | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    engine = engine or create_async_engine(
        settings.database_url(),
        pool_size=settings.database_pool_size,
        pool_pre_ping=True,
    )

    probe_engine = probe_engine or create_probe_engine(settings.database_url())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = engine
        app.state.probe_engine = probe_engine
        yield
        await probe_engine.dispose()
        await engine.dispose()

    app = FastAPI(title="AIAD API", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.oidc = oidc or EntraOidc(settings)
    app.add_middleware(
        SessionGuardMiddleware,
        lookup=session_lookup or (lambda h: lookup_session(engine, h)),
    )
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(me_router)
    app.include_router(widgets_router)
    app.add_exception_handler(RequestValidationError, problem_details_handler)
    return app
