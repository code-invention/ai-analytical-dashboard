"""Notion OAuth tokens: the code exchange, the refresh and the single-flight store (REQ-096).

ADR-009, Amendment 2026-12-07. This is the only module that reads or writes the stored OAuth
tokens. The OAuth client talks to the fixed host `api.notion.com`. No message, log or error
here holds a token, a code or the client secret: only a result class.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx
import structlog
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.sync.credentials import seal, unseal
from aiad.tenancy.worker import run_job

log = structlog.get_logger()

NOTION_API = "https://api.notion.com"
AUTHORIZE_URL = f"{NOTION_API}/v1/oauth/authorize"
TOKEN_PATH = "/v1/oauth/token"  # noqa: S105 - a URL path, not a secret
OAUTH_TIMEOUT_SECONDS = 10.0
# The lock transaction may outlive the 10 s call, so the database does not end it too early.
LOCK_TIMEOUT_MS = 30_000
SOURCE = "notion"

OAuthFailure = Literal["invalid_grant", "invalid_client", "unreachable"]


class OAuthError(Exception):
    """The token endpoint refused or did not answer; `failure` is the only detail."""

    def __init__(self, failure: OAuthFailure) -> None:
        super().__init__(failure)
        self.failure = failure


class SourceAccessEnded(Exception):  # noqa: N818 - the class name is stored in the run log
    """The Notion access ended and AIAD cannot refresh it. The Admin must connect again."""


class OAuthClientRejected(Exception):  # noqa: N818 - the class name is stored in the run log
    """Notion refused the client ID or the client secret of the environment."""


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str
    bot_id: str
    expires_in: int | None = None


def oauth_configured(settings: Settings) -> bool:
    return all(
        (
            settings.notion_oauth_client_id,
            settings.notion_oauth_client_secret.get_secret_value(),
            settings.notion_oauth_redirect_uri,
        )
    )


def authorize_url(settings: Settings, state: str) -> str:
    """The redirect URI comes from the setting only, never from the request."""
    query = httpx.QueryParams(
        {
            "client_id": settings.notion_oauth_client_id,
            "redirect_uri": settings.notion_oauth_redirect_uri,
            "response_type": "code",
            "owner": "user",
            "state": state,
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


class NotionOAuthClient:
    """Small client of the Notion token endpoint; the transport is a seam for the tests."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self._settings = settings
        self._transport = transport

    async def exchange_code(self, code: str) -> TokenSet:
        return await self._post(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._settings.notion_oauth_redirect_uri,
            }
        )

    async def refresh(self, refresh_token: str) -> TokenSet:
        return await self._post({"grant_type": "refresh_token", "refresh_token": refresh_token})

    async def _post(self, body: Mapping[str, str]) -> TokenSet:
        auth = httpx.BasicAuth(
            self._settings.notion_oauth_client_id,
            self._settings.notion_oauth_client_secret.get_secret_value(),
        )
        try:
            async with httpx.AsyncClient(
                base_url=NOTION_API,
                timeout=OAUTH_TIMEOUT_SECONDS,
                follow_redirects=False,
                transport=self._transport,
            ) as http:
                response = await http.post(TOKEN_PATH, json=dict(body), auth=auth)
        except httpx.HTTPError:
            raise OAuthError("unreachable") from None
        return _parse(response)


def _parse(response: httpx.Response) -> TokenSet:
    if response.status_code >= 500 or response.status_code == 429:
        raise OAuthError("unreachable")
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code != 200 or not isinstance(data, dict):
        error = data.get("error") if isinstance(data, dict) else None
        raise OAuthError("invalid_client" if error == "invalid_client" else "invalid_grant")
    try:
        access, refresh = str(data["access_token"]), str(data["refresh_token"])
    except KeyError:
        raise OAuthError("invalid_grant") from None
    expires = data.get("expires_in")
    return TokenSet(
        access,
        refresh,
        str(data.get("bot_id", "")),
        expires if isinstance(expires, int) and expires > 0 else None,
    )


def token_values(tokens: TokenSet, now: datetime | None = None) -> dict[str, str]:
    """The values to seal. Owner, workspace name and icon are never stored (REQ-077)."""
    now = now or datetime.now(UTC)
    values = {
        "access_token": tokens.access_token,
        "refresh_token": tokens.refresh_token,
        "bot_id": tokens.bot_id,
        "obtained_at": now.isoformat(),
    }
    if tokens.expires_in is not None:
        values["expires_at"] = (now + timedelta(seconds=tokens.expires_in)).isoformat()
    return values


_LOCK = text(
    "SELECT pg_advisory_xact_lock(hashtext('aiad.oauth.refresh:'"
    " || current_setting('app.tenant_id') || '\\:notion'))"
)
_TIMEOUTS = text(
    "SELECT set_config('statement_timeout', :ms, true),"
    " set_config('idle_in_transaction_session_timeout', :ms, true)"
)
_READ = text(
    "SELECT ciphertext FROM app.connector_credential WHERE source = 'notion' AND kind = 'oauth'"
)
_STORE = text("SELECT app.store_refreshed_token('notion', :old, :new)")


async def refresh_stored_token(
    engine: AsyncEngine,
    key: bytes,
    client: NotionOAuthClient,
    tenant_id: str,
    token_in_use: str,
) -> str:
    """Give a new access token to a caller whose token `token_in_use` Notion refused.

    One transaction holds an advisory lock, so two processes do not refresh together. When the
    stored token is no longer `token_in_use`, another process refreshed: use that one.
    Raises SourceAccessEnded when Notion refuses the refresh token, OAuthClientRejected when it
    refuses the client, and OAuthError("unreachable") for a network failure.
    """

    outcome = "refreshed"
    notion_answered = False

    async def job(session: AsyncSession) -> str:
        nonlocal outcome, notion_answered
        await session.execute(_TIMEOUTS, {"ms": str(LOCK_TIMEOUT_MS)})
        await session.execute(_LOCK)
        blob = (await session.execute(_READ)).scalar_one_or_none()
        # No OAuth row: an Admin removed the access or replaced it with an API key during the
        # run. The run cannot go on with this access, so it ends as an ended access.
        if blob is None:
            raise SourceAccessEnded("no stored OAuth access")
        stored = unseal(key, tenant_id, SOURCE, bytes(blob))
        if "refresh_token" not in stored:
            raise SourceAccessEnded("no stored refresh token")
        if stored.get("access_token") not in (None, token_in_use):
            outcome = "reused"
            return stored["access_token"]
        try:
            tokens = await client.refresh(stored["refresh_token"])
        except OAuthError as exc:
            if exc.failure == "invalid_grant":
                raise SourceAccessEnded("the refresh token ended") from None
            if exc.failure == "invalid_client":
                raise OAuthClientRejected("the client was refused") from None
            raise
        notion_answered = True
        new_blob = seal(key, tenant_id, SOURCE, token_values(tokens))
        stored_ok = (await session.execute(_STORE, {"old": blob, "new": new_blob})).scalar_one()
        if not stored_ok:
            outcome = "refresh_not_saved"
            log.warning("oauth_refresh", source=SOURCE, result=outcome)
        return tokens.access_token

    try:
        # The commit runs when run_job leaves its transaction, so it is inside this try.
        result = await run_job(engine, tenant_id, job)
    except SQLAlchemyError:
        if notion_answered:
            # Notion rotated the tokens and the database did not keep them (ADR-009, item 4).
            log.warning("oauth_refresh", source=SOURCE, result="refresh_not_saved")
        raise
    if outcome != "refresh_not_saved":
        log.info("oauth_refresh", source=SOURCE, result=outcome)
    return result
