"""OAuth start and callback for every provider of the table (AIAD-384, AIAD-492, ADR-009).

`start` makes a single-use `state`, bound to the session and the tenant, and redirects to the
provider. For a provider with PKCE it also seals a code verifier into the `state` row.
`callback` consumes the `state` (and the verifier) in one DELETE, exchanges the code on the
server, stores the tokens encrypted and redirects to the dialog. The browser never gets a token,
a code, a verifier or a secret: the redirects carry fixed values only (REQ-068, REQ-070).
`{source}` is the name in the API path; the provider table gives the stored source name.
"""

import base64
import hashlib
import secrets
from collections.abc import Mapping, Sequence
from typing import Any

import httpx
import structlog
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.admin.audit import record_admin_change
from aiad.auth.guards import AdminContext
from aiad.auth.session import SESSION_COOKIE, hash_session_id, problem
from aiad.config import Settings
from aiad.model.sync import Connector as ConnectorRow
from aiad.model.sync import ConnectorCredential
from aiad.sync.budget import budget_for
from aiad.sync.connector_config import jira_site_changes
from aiad.sync.credentials import (
    CredentialError,
    load_credentials,
    parse_key,
    save_credentials,
    seal,
    unseal,
)
from aiad.sync.factories import DEFAULT_LIMIT, DEFAULT_WINDOW_SECONDS, jira_sites
from aiad.sync.oauth_providers import PROVIDERS, OAuthProvider
from aiad.sync.oauth_revoke import revoke_after_replace
from aiad.sync.oauth_tokens import (
    OAuthClient,
    OAuthError,
    authorize_url,
    oauth_configured,
    token_values,
)
from aiad.tenancy.context import TenantContext, tenant_session

log = structlog.get_logger()

router = APIRouter(prefix="/api/admin/connectors/{source}/oauth", tags=["admin-connectors"])

_PURGE_OLD = text(
    "DELETE FROM app.oauth_state WHERE tenant_id = :t AND"
    " ((session_hash = :s AND source = :src) OR created_at < now() - interval '10 minutes')"
)
_INSERT = text(
    "INSERT INTO app.oauth_state (state_hash, session_hash, tenant_id, source, code_verifier)"
    " VALUES (:h, :s, :t, :src, :v)"
)
# One statement: a state works once, also with two parallel callbacks (ADR-009, item 6).
_CONSUME = text(
    "DELETE FROM app.oauth_state WHERE state_hash = :h AND session_hash = :s AND tenant_id = :t"
    " AND source = :src AND created_at > now() - interval '10 minutes' RETURNING code_verifier"
)


def _state_hash(state: str) -> bytes:
    return hashlib.sha256(state.encode()).digest()


def _challenge(verifier: str) -> str:
    return (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )


def _verifier_aad(source: str) -> str:
    return f"oauth_state:{source}"  # the AAD is tenant_id:oauth_state:<source>


def _provider(request: Request, api_name: str) -> OAuthProvider | None:
    """The provider for this path name, or None when the API must answer 404 (no state touched)."""
    provider = next((p for p in PROVIDERS.values() if p.api_name == api_name), None)
    if provider is None or not oauth_configured(request.app.state.settings, provider.source):
        return None
    return provider


def _not_available(request: Request, api_name: str) -> Response:
    known = next((p for p in PROVIDERS.values() if p.api_name == api_name), None)
    label = known.label if known else "This"
    return problem(
        404, "Not found", f"{label} sign-in is not set up for this environment.", request.url.path
    )


def _safe_redirect(location: str, status_code: int) -> RedirectResponse:
    response = RedirectResponse(location, status_code=status_code)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.get("/start")
async def oauth_start(request: Request, context: AdminContext, source: str) -> Response:
    settings: Settings = request.app.state.settings
    provider = _provider(request, source)
    if provider is None:
        return _not_available(request, source)
    key: bytes | None = None
    if provider.pkce:
        try:
            key = parse_key(settings.credentials_encryption_key.get_secret_value())
        except ValueError:
            return problem(
                503, "Not configured", "Credential storage is not configured.", request.url.path
            )
    session_hash = hash_session_id(request.cookies.get(SESSION_COOKIE, ""))
    state = secrets.token_urlsafe(32)
    location = authorize_url(settings, provider.source, state)
    sealed: bytes | None = None
    if key is not None:
        verifier = secrets.token_urlsafe(32)  # ADR-009 item 5; 43 characters (RFC 7636)
        sealed = seal(
            key, context.tenant_id, _verifier_aad(provider.source), {"code_verifier": verifier}
        )
        challenge = httpx.QueryParams({"code_challenge": _challenge(verifier)})
        location += f"&{challenge}&code_challenge_method=S256"
    async with tenant_session(request.app.state.engine, context) as session:
        params = {"s": session_hash, "t": context.tenant_id, "src": provider.source}
        await session.execute(_PURGE_OLD, params)
        await session.execute(_INSERT, {**params, "h": _state_hash(state), "v": sealed})
    return _safe_redirect(location, 302)


@router.get("/callback")
async def oauth_callback(
    request: Request,
    context: AdminContext,
    source: str,
    state: str = "",
    code: str = "",
    error: str = "",
) -> Response:
    app_state = request.app.state
    settings: Settings = app_state.settings
    provider = _provider(request, source)
    if provider is None:
        return _not_available(request, source)
    stored_source = provider.source
    dialog = f"/admin/data-sources?connect={provider.api_name}"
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
                    "src": stored_source,
                },
            )
        ).first()
    # The hash lookup is the constant-time compare: the database sees a digest, not the state.
    if consumed is None:
        log.info("oauth_callback", source=stored_source, result="bad_state")
        # ADR-009 item 6: save nothing, back to step 1 with the same fixed failure as the others.
        return _safe_redirect(f"{dialog}&step=1&oauth=failed", 303)
    if error or not code:
        result = "stopped" if error == "access_denied" else "failed"
        log.info("oauth_callback", source=stored_source, result=result)
        return _safe_redirect(f"{dialog}&step=1&oauth={result}", 303)
    verifier: str | None = None
    if provider.pkce:
        try:
            if consumed[0] is None:
                raise CredentialError("no verifier")
            verifier = unseal(
                parse_key(key_value),
                context.tenant_id,
                _verifier_aad(stored_source),
                bytes(consumed[0]),
            )["code_verifier"]
        except (CredentialError, ValueError, KeyError):
            log.info("oauth_callback", source=stored_source, result="no_verifier")
            return _safe_redirect(f"{dialog}&step=1&oauth=failed", 303)
    clients: dict[str, OAuthClient] = getattr(app_state, "oauth_clients", {})
    client = clients.get(stored_source) or OAuthClient(settings, stored_source)
    try:
        tokens = await client.exchange_code(code, verifier)
    except OAuthError as exc:
        log.info("oauth_callback", source=stored_source, result=exc.failure)
        return _safe_redirect(f"{dialog}&step=1&oauth=failed", 303)
    try:
        key = parse_key(key_value)
        values = token_values(tokens)
        old = await _store(app_state.engine, key, context, provider, values)
    except (CredentialError, ValueError, SQLAlchemyError):
        # A database failure shows the same fixed failure as a refused code; nothing is stored.
        log.info("oauth_callback", source=stored_source, result="not_saved")
        return _safe_redirect(f"{dialog}&step=1&oauth=failed", 303)
    if stored_source == "jira":
        await _store_site(request, context, values["access_token"])
    # The new access is saved: end the old grant. A failed revoke keeps the new access
    # (AIAD-469), but the old grant can still be active, as it is for a provider without a
    # revoke call: a fixed flag tells the page to warn the Admin (ADR-009 items 8 and 10). The
    # flag holds no value from the provider.
    revoked = await revoke_after_replace(provider, client, old, values)
    log.info("oauth_callback", source=stored_source, result="saved")
    flag = _REVOKE_FLAGS.get(revoked or "", "")
    return _safe_redirect(f"{dialog}&step=2{flag}", 303)


# The old grant can still be active: the revoke call failed, or AIAD has no call to end it.
_REVOKE_FLAGS = {"failed": "&revoke=failed", "not_revoked": "&revoke=none"}


def jira_config_after_sign_in(
    stored: Mapping[str, Any], sites: Sequence[tuple[str, str]]
) -> dict[str, Any]:
    """The Jira config after a sign-in whose access covers `sites` (REQ-097).

    Exactly one site is stored. The selected projects and the sprint field belong to the stored
    site address: for another site they are removed, so the sync reads nothing until the Admin
    selects again. With no site or several, a stored site ID stays only when the new access
    covers it. Without a site ID the connector does not start, and the Admin selects a site.
    """
    config = dict(stored)
    if len(sites) == 1:
        cloud_id, address = sites[0]
        if jira_site_changes(config, address):
            config.pop("projects", None)
            config.pop("sprintField", None)
        config.update(cloudId=cloud_id, baseUrl=address)
    elif config.get("cloudId") not in dict(sites):
        config.pop("cloudId", None)
    return config


async def _store(
    engine: AsyncEngine,
    key: bytes,
    context: TenantContext,
    provider: OAuthProvider,
    values: dict[str, str],
) -> dict[str, str] | None:
    """Save the access; return the old stored values (for the revoke), or None."""
    source = provider.source
    async with tenant_session(engine, context) as session:
        had_access = (
            await session.execute(
                select(ConnectorCredential.source).where(
                    ConnectorCredential.tenant_id == context.tenant_id,
                    ConnectorCredential.source == source,
                )
            )
        ).first()
        old: dict[str, str] | None = None
        if had_access:
            try:
                old = await load_credentials(session, key, context.tenant_id, source)
            except CredentialError:
                old = None
        await save_credentials(session, key, context.tenant_id, source, values, kind="oauth")
        # A new access ends a pause, as the key path does.
        row_config = (
            await session.execute(
                select(ConnectorRow.config).where(
                    ConnectorRow.tenant_id == context.tenant_id, ConnectorRow.source == source
                )
            )
        ).scalar_one_or_none()
        if row_config is not None and "paused" in row_config:
            config = {k: v for k, v in row_config.items() if k != "paused"}
            await session.execute(
                insert(ConnectorRow)
                .values(tenant_id=context.tenant_id, source=source, config=config)
                .on_conflict_do_update(
                    index_elements=["tenant_id", "source"], set_={"config": config}
                )
            )
        await record_admin_change(
            session,
            context,
            "connector.access_replaced" if had_access else "connector.access_saved",
            provider.api_name,
        )
    return old


async def _store_site(request: Request, context: AdminContext, access_token: str) -> None:
    """After a Jira sign-in, make the stored site agree with the new access (REQ-097).

    The rules are in `jira_config_after_sign_in`. A failed read never fails the sign-in, and
    only the exception class is logged: a site ID that the access does not cover gets no data,
    because the Atlassian gateway refuses the call."""
    state = request.app.state
    budget = state.budgets.setdefault(
        (context.tenant_id, "jira"),
        budget_for(state.settings, limit=DEFAULT_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS),
    )
    try:
        sites = await jira_sites(budget, token=access_token)
        log.info("oauth_sites", source="jira", count=len(sites))
        async with tenant_session(state.engine, context) as session:
            stored = (
                await session.execute(
                    select(ConnectorRow.config)
                    .where(
                        ConnectorRow.tenant_id == context.tenant_id,
                        ConnectorRow.source == "jira",
                    )
                    .with_for_update()
                )
            ).scalar_one_or_none()
            config = jira_config_after_sign_in(stored or {}, sites)
            if config == (stored or {}):
                return
            await session.execute(
                insert(ConnectorRow)
                .values(tenant_id=context.tenant_id, source="jira", config=config)
                .on_conflict_do_update(
                    index_elements=["tenant_id", "source"], set_={"config": config}
                )
            )
            if (stored or {}).get("projects") and "projects" not in config:
                # The sign-in removed the project selection of the old site: the audit trail
                # shows it, as it does for a change through `PUT /{source}`.
                await record_admin_change(session, context, "connector.selection_changed", "jira")
    except Exception as exc:  # noqa: BLE001 - the sign-in stays saved; the Admin selects later
        log.info("oauth_sites", source="jira", result="failed", error_type=type(exc).__name__)
