"""OAuth tokens: the code exchange, the refresh and the single-flight store (REQ-096, REQ-097).

ADR-009, Amendments 2026-12-07 and 2026-12-17. This is the only module that reads or writes the
stored OAuth tokens. The client talks to the fixed token URL of its provider
(`oauth_providers.py`). No message, log or error here holds a token, a code, a verifier or the
client secret: only a result class.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol

import httpx
import structlog
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.sync.credentials import seal, unseal
from aiad.sync.oauth_providers import ACCOUNT_KEY, OAuthProvider, provider_for
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job

log = structlog.get_logger()

OAUTH_TIMEOUT_SECONDS = 10.0
# The lock transaction may outlive the 10 s call, so the database does not end it too early.
LOCK_TIMEOUT_MS = 30_000
# A token that ends within this margin is refreshed before the request.
EXPIRY_MARGIN = timedelta(minutes=5)

OAuthFailure = Literal["invalid_grant", "invalid_client", "unreachable", "unauthorized"]


class OAuthError(Exception):
    """The token endpoint refused or did not answer; `failure` is the only detail."""

    def __init__(self, failure: OAuthFailure) -> None:
        super().__init__(failure)
        self.failure = failure


class SourceAccessEnded(Exception):  # noqa: N818 - the class name is stored in the run log
    """The access ended and AIAD cannot refresh it. The Admin must connect again."""


class OAuthClientRejected(Exception):  # noqa: N818 - the class name is stored in the run log
    """The provider refused the client ID or the client secret of the environment."""


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str
    account_id: str = ""
    expires_in: int | None = None


def _setting(settings: Settings, source: str, name: str) -> str:
    value = getattr(settings, f"{provider_for(source).source}_oauth_{name}")
    return str(value.get_secret_value() if isinstance(value, SecretStr) else value)


def oauth_configured(settings: Settings, source: str) -> bool:
    """True only for an enabled provider with its three settings set; others do not matter."""
    return provider_for(source).enabled and all(
        _setting(settings, source, n) for n in ("client_id", "client_secret", "redirect_uri")
    )


def authorize_url(settings: Settings, source: str, state: str) -> str:
    """The redirect URI comes from the setting only, never from the request."""
    provider = provider_for(source)
    params = {
        "client_id": _setting(settings, source, "client_id"),
        "redirect_uri": _setting(settings, source, "redirect_uri"),
        "response_type": "code",
        **provider.authorize_params,
        "state": state,
    }
    if provider.scopes:
        params["scope"] = " ".join(provider.scopes)
    return f"{provider.authorize_url}?{httpx.QueryParams(params)}"


class OAuthClient:
    """Small client of the token endpoint of one provider; the transport is a seam for tests."""

    def __init__(
        self, settings: Settings, source: str, transport: httpx.AsyncBaseTransport | None = None
    ):
        self._settings = settings
        self.source = source
        self._provider = provider_for(source)
        self._transport = transport

    async def exchange_code(self, code: str, code_verifier: str | None = None) -> TokenSet:
        body = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": _setting(self._settings, self.source, "redirect_uri"),
        }
        if code_verifier:
            body["code_verifier"] = code_verifier
        tokens = await self._post(body)
        if not tokens.refresh_token:
            raise OAuthError("invalid_grant")  # AIAD cannot keep the access without one
        return tokens

    async def refresh(self, refresh_token: str) -> TokenSet:
        tokens = await self._post({"grant_type": "refresh_token", "refresh_token": refresh_token})
        # A provider that does not rotate sends no new refresh token: the stored one stays.
        return replace(tokens, refresh_token=tokens.refresh_token or refresh_token)

    async def revoke(self, token: str) -> None:
        """Ask the provider to end one grant (RFC 7009). Raises OAuthError with the class only.

        "unauthorized" is a 401: the token in hand is no longer valid, so a refresh may help.
        """
        url = self._provider.revoke_url
        if url is None:
            raise ValueError("no revoke call for this provider")
        response = await self._send(url, {"token": token})
        if response.status_code == 401:
            raise OAuthError("unauthorized")
        if response.status_code >= 500 or response.status_code == 429:
            raise OAuthError("unreachable")
        if not 200 <= response.status_code < 300:
            raise OAuthError("invalid_grant")

    async def _post(self, body: Mapping[str, str]) -> TokenSet:
        return _parse(await self._send(self._provider.token_url, body), self._provider)

    async def _send(self, url: str, body: Mapping[str, str]) -> httpx.Response:
        client_id = _setting(self._settings, self.source, "client_id")
        secret = _setting(self._settings, self.source, "client_secret")
        data = dict(body)
        auth: httpx.Auth | None = None
        if self._provider.client_auth == "basic":
            auth = httpx.BasicAuth(client_id, secret)
        else:
            data |= {"client_id": client_id, "client_secret": secret}
        form = self._provider.body_encoding == "form"
        try:
            async with httpx.AsyncClient(
                auth=auth,
                timeout=OAUTH_TIMEOUT_SECONDS,
                follow_redirects=False,
                transport=self._transport,
            ) as http:
                return await http.post(
                    url,
                    data=data if form else None,
                    json=None if form else data,
                )
        except httpx.HTTPError:
            raise OAuthError("unreachable") from None


def _parse(response: httpx.Response, provider: OAuthProvider) -> TokenSet:
    """Reads the named fields only: the identity of the approving user is never picked up."""
    if response.status_code >= 500 or response.status_code == 429:
        raise OAuthError("unreachable")
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code != 200 or not isinstance(data, dict):
        error = data.get("error") if isinstance(data, dict) else None
        raise OAuthError("invalid_client" if error == "invalid_client" else "invalid_grant")
    access = data.get("access_token")
    if not access:
        raise OAuthError("invalid_grant")
    expires = data.get("expires_in")
    account = data.get(provider.account_field) if provider.account_field else None
    return TokenSet(
        str(access),
        str(data.get("refresh_token") or ""),
        str(account or ""),
        expires if isinstance(expires, int) and expires > 0 else None,
    )


def token_values(tokens: TokenSet, now: datetime | None = None) -> dict[str, str]:
    """The values to seal. The approving user and each name or icon are never stored (REQ-077)."""
    now = now or datetime.now(UTC)
    values = {
        "access_token": tokens.access_token,
        "refresh_token": tokens.refresh_token,
        "obtained_at": now.isoformat(),
    }
    if tokens.account_id:
        values[ACCOUNT_KEY] = tokens.account_id
    if tokens.expires_in is not None:
        values["expires_at"] = (now + timedelta(seconds=tokens.expires_in)).isoformat()
    return values


_LOCK = text(
    "SELECT pg_advisory_xact_lock(hashtext('aiad.oauth.refresh:'"
    " || current_setting('app.tenant_id') || ':' || CAST(:source AS text)))"
)
_TIMEOUTS = text(
    "SELECT set_config('statement_timeout', :ms, true),"
    " set_config('idle_in_transaction_session_timeout', :ms, true)"
)
_READ = text(
    "SELECT ciphertext FROM app.connector_credential WHERE source = :source AND kind = 'oauth'"
)
# A Management chat user cannot read the table: the function of migration 0033 gives the row.
_READ_AGENT = text("SELECT app.agent_source_credential(:source)")
_STORE = text("SELECT app.store_refreshed_token(:source, :old, :new)")


@dataclass(frozen=True)
class StoredAccess:
    access_token: str
    expires_at: datetime | None = None


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _parse_expiry(value: str | None) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value) if value else None
    except ValueError:
        return None
    return parsed if parsed is None or parsed.tzinfo else parsed.replace(tzinfo=UTC)


async def refresh_stored_token(
    engine: AsyncEngine,
    key: bytes,
    client: OAuthClient,
    tenant_id: str,
    token_in_use: str,
) -> str:
    """The access token of `refresh_stored_access`, for a caller that needs no expiry."""
    return (await refresh_stored_access(engine, key, client, tenant_id, token_in_use)).access_token


async def refresh_stored_access(
    engine: AsyncEngine,
    key: bytes,
    client: OAuthClient,
    tenant_id: str,
    token_in_use: str,
    now: Callable[[], datetime] = _utcnow,
    context: TenantContext | None = None,
) -> StoredAccess:
    """Give a new access token to a caller whose token `token_in_use` the provider refused.

    One transaction holds an advisory lock, so two processes do not refresh together. When the
    stored token is no longer `token_in_use`, another process refreshed: use that one.
    The lock is per tenant and source. Raises SourceAccessEnded when the provider refuses the
    refresh token, OAuthClientRejected when it refuses the client, and OAuthError("unreachable")
    for a network failure.

    Without `context` the job runs as the worker. An API caller passes its tenant context: an
    Admin reads the table, a Management chat user reads through the function of migration 0033;
    both store through `app.store_refreshed_token`, which accepts the roles admin and management.
    """

    source = client.source
    outcome = "refreshed"
    provider_answered = False

    async def job(session: AsyncSession) -> StoredAccess:
        nonlocal outcome, provider_answered
        await session.execute(_TIMEOUTS, {"ms": str(LOCK_TIMEOUT_MS)})
        await session.execute(_LOCK, {"source": source})
        agent_read = context is not None and "admin" not in context.roles
        read = _READ_AGENT if agent_read else _READ
        blob = (await session.execute(read, {"source": source})).scalar_one_or_none()
        # No OAuth row: an Admin removed the access or replaced it with an API key during the
        # run. The run cannot go on with this access, so it ends as an ended access.
        if blob is None:
            raise SourceAccessEnded("no stored OAuth access")
        stored = unseal(key, tenant_id, source, bytes(blob))
        if "refresh_token" not in stored:
            raise SourceAccessEnded("no stored refresh token")
        if stored.get("access_token") not in (None, token_in_use):
            outcome = "reused"
            return StoredAccess(stored["access_token"], _parse_expiry(stored.get("expires_at")))
        try:
            tokens = await client.refresh(stored["refresh_token"])
        except OAuthError as exc:
            if exc.failure == "invalid_grant":
                raise SourceAccessEnded("the refresh token ended") from None
            if exc.failure == "invalid_client":
                raise OAuthClientRejected("the client was refused") from None
            raise
        provider_answered = True
        values = token_values(tokens, now())
        new_blob = seal(key, tenant_id, source, values)
        stored_ok = (
            await session.execute(_STORE, {"source": source, "old": blob, "new": new_blob})
        ).scalar_one()
        if not stored_ok:
            outcome = "refresh_not_saved"
            log.warning("oauth_refresh", source=source, result=outcome)
        return StoredAccess(tokens.access_token, _parse_expiry(values.get("expires_at")))

    try:
        # The commit runs when run_job leaves its transaction, so it is inside this try.
        if context is None:
            result = await run_job(engine, tenant_id, job)
        else:
            async with tenant_session(engine, context) as session:
                result = await job(session)
    except SQLAlchemyError:
        if provider_answered:
            # The provider rotated the tokens and the database did not keep them (ADR-009, item 4).
            log.warning("oauth_refresh", source=source, result="refresh_not_saved")
        raise
    if outcome != "refresh_not_saved":
        log.info("oauth_refresh", source=source, result=outcome)
    return result


class BearerSource(Protocol):
    """What a source client needs from an OAuth access (AIAD-493)."""

    @property
    def held(self) -> str:
        """The token in hand, with no refresh."""
        ...

    async def token(self) -> str: ...

    async def refresh(self, refused: str) -> str: ...


class OAuthAccess:
    """The one way to get a valid access token of one tenant and source.

    `token()` refreshes under the lock when `expires_at` is less than 5 minutes away; an access
    without `expires_at` never refreshes here. `refresh(refused)` answers a 401 for the
    token that the provider refused. A caller needs no other refresh code.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        key: bytes,
        client: OAuthClient,
        tenant_id: str,
        stored: Mapping[str, str],
        now: Callable[[], datetime] = _utcnow,
        *,
        context: TenantContext | None = None,
    ) -> None:
        self._args = (engine, key, client, tenant_id)
        self._now = now
        self._context = context
        self._access = StoredAccess(stored["access_token"], _parse_expiry(stored.get("expires_at")))

    @property
    def held(self) -> str:
        return self._access.access_token

    async def token(self) -> str:
        expires = self._access.expires_at
        if expires is not None and self._now() >= expires - EXPIRY_MARGIN:
            return await self.refresh(self._access.access_token)
        return self._access.access_token

    async def refresh(self, refused: str) -> str:
        self._access = await refresh_stored_access(*self._args, refused, self._now, self._context)
        return self._access.access_token
