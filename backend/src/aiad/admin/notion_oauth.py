"""Connect TeamOS with Notion OAuth: start and callback (AIAD-384, REQ-096, ADR-009).

`start` makes a single-use `state`, bound to the session and the tenant, and redirects to Notion.
`callback` consumes the `state` in one DELETE, exchanges the code on the server, stores the
tokens encrypted and redirects to the dialog. The browser never gets a token, a code or a
secret: the redirects carry fixed values only (REQ-068, REQ-070).
"""

import hashlib
import secrets

import structlog
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.admin.audit import record_admin_change
from aiad.admin.onboarding import ensure_onboarded
from aiad.auth.guards import AdminContext
from aiad.auth.session import SESSION_COOKIE, hash_session_id, problem
from aiad.config import Settings
from aiad.model.sync import Connector as ConnectorRow
from aiad.model.sync import ConnectorCredential
from aiad.sync.credentials import CredentialError, parse_key, save_credentials
from aiad.sync.oauth_tokens import (
    NotionOAuthClient,
    OAuthError,
    authorize_url,
    oauth_configured,
    token_values,
)
from aiad.tenancy.context import TenantContext, tenant_session

log = structlog.get_logger()

router = APIRouter(prefix="/api/admin/connectors/teamos/oauth", tags=["admin-connectors"])

SOURCE = "notion"
API_SOURCE = "teamos"
DIALOG = "/admin/data-sources?connect=teamos"
NOT_AVAILABLE = "Notion sign-in is not set up for this environment."

_PURGE_OLD = text(
    "DELETE FROM app.oauth_state WHERE tenant_id = :t AND"
    " ((session_hash = :s AND source = :src) OR created_at < now() - interval '10 minutes')"
)
_INSERT = text(
    "INSERT INTO app.oauth_state (state_hash, session_hash, tenant_id, source)"
    " VALUES (:h, :s, :t, :src)"
)
# One statement: a state works once, also with two parallel callbacks (ADR-009, item 6).
_CONSUME = text(
    "DELETE FROM app.oauth_state WHERE state_hash = :h AND session_hash = :s AND tenant_id = :t"
    " AND source = :src AND created_at > now() - interval '10 minutes' RETURNING 1"
)


def _state_hash(state: str) -> bytes:
    return hashlib.sha256(state.encode()).digest()


def _safe_redirect(location: str, status_code: int) -> RedirectResponse:
    response = RedirectResponse(location, status_code=status_code)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.get("/start")
async def oauth_start(request: Request, context: AdminContext) -> Response:
    settings: Settings = request.app.state.settings
    if not oauth_configured(settings):
        return problem(404, "Not found", NOT_AVAILABLE, request.url.path)
    if (blocked := await ensure_onboarded(request, context)) is not None:
        return blocked
    session_hash = hash_session_id(request.cookies.get(SESSION_COOKIE, ""))
    state = secrets.token_urlsafe(32)
    async with tenant_session(request.app.state.engine, context) as session:
        params = {"s": session_hash, "t": context.tenant_id, "src": SOURCE}
        await session.execute(_PURGE_OLD, params)
        await session.execute(_INSERT, {**params, "h": _state_hash(state)})
    return _safe_redirect(authorize_url(settings, state), 302)


@router.get("/callback")
async def oauth_callback(
    request: Request,
    context: AdminContext,
    state: str = "",
    code: str = "",
    error: str = "",
) -> Response:
    app_state = request.app.state
    settings: Settings = app_state.settings
    if not oauth_configured(settings):
        return problem(404, "Not found", NOT_AVAILABLE, request.url.path)
    key_value = settings.credentials_encryption_key.get_secret_value()
    if not key_value:
        return problem(
            503, "Not configured", "Credential storage is not configured.", request.url.path
        )
    session_hash = hash_session_id(request.cookies.get(SESSION_COOKIE, ""))
    async with tenant_session(app_state.engine, context) as session:
        consumed = (
            await session.execute(
                _CONSUME,
                {
                    "h": _state_hash(state),
                    "s": session_hash,
                    "t": context.tenant_id,
                    "src": SOURCE,
                },
            )
        ).first()
    # The hash lookup is the constant-time compare: the database sees a digest, not the state.
    if consumed is None:
        log.info("oauth_callback", source=SOURCE, result="bad_state")
        # ADR-009 item 6: save nothing, back to step 1 with the same fixed failure as the others.
        return _safe_redirect(f"{DIALOG}&step=1&oauth=failed", 303)
    # The browser navigates here, so an incomplete checklist redirects like the other failures.
    if await ensure_onboarded(request, context) is not None:
        log.info("oauth_callback", source=SOURCE, result="not_onboarded")
        return _safe_redirect(f"{DIALOG}&step=1&oauth=failed", 303)
    if error or not code:
        result = "stopped" if error == "access_denied" else "failed"
        log.info("oauth_callback", source=SOURCE, result=result)
        return _safe_redirect(f"{DIALOG}&step=1&oauth={result}", 303)
    client: NotionOAuthClient = getattr(app_state, "notion_oauth", None) or NotionOAuthClient(
        settings
    )
    try:
        tokens = await client.exchange_code(code)
    except OAuthError as exc:
        log.info("oauth_callback", source=SOURCE, result=exc.failure)
        return _safe_redirect(f"{DIALOG}&step=1&oauth=failed", 303)
    try:
        key = parse_key(key_value)
        await _store(app_state.engine, key, context, token_values(tokens))
    except (CredentialError, ValueError, SQLAlchemyError):
        # A database failure shows the same fixed failure as a refused code; nothing is stored.
        log.info("oauth_callback", source=SOURCE, result="not_saved")
        return _safe_redirect(f"{DIALOG}&step=1&oauth=failed", 303)
    log.info("oauth_callback", source=SOURCE, result="saved")
    return _safe_redirect(f"{DIALOG}&step=2", 303)


async def _store(
    engine: AsyncEngine, key: bytes, context: TenantContext, values: dict[str, str]
) -> None:
    async with tenant_session(engine, context) as session:
        had_access = (
            await session.execute(
                select(ConnectorCredential.source).where(
                    ConnectorCredential.tenant_id == context.tenant_id,
                    ConnectorCredential.source == SOURCE,
                )
            )
        ).first()
        await save_credentials(session, key, context.tenant_id, SOURCE, values, kind="oauth")
        # A new access ends a pause, as the key path does.
        row_config = (
            await session.execute(
                select(ConnectorRow.config).where(
                    ConnectorRow.tenant_id == context.tenant_id, ConnectorRow.source == SOURCE
                )
            )
        ).scalar_one_or_none()
        if row_config is not None and "paused" in row_config:
            config = {k: v for k, v in row_config.items() if k != "paused"}
            await session.execute(
                insert(ConnectorRow)
                .values(tenant_id=context.tenant_id, source=SOURCE, config=config)
                .on_conflict_do_update(
                    index_elements=["tenant_id", "source"], set_={"config": config}
                )
            )
        await record_admin_change(
            session,
            context,
            "connector.access_replaced" if had_access else "connector.access_saved",
            API_SOURCE,
        )
