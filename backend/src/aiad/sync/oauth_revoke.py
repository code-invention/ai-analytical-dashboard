"""End an OAuth grant at the provider on remove and replace (AIAD-469, ADR-009 items 8 and 10).

The provider table says if a provider has a revoke call. A failed revoke never stops a deletion
or a replacement: the caller gets a result class, the log gets the failure class, and no token
value is in a log, an exception text or a message.
"""

from collections.abc import Awaitable, Callable, Mapping
from typing import Literal

import structlog

from aiad.sync.oauth_providers import ACCOUNT_KEY, OAuthProvider
from aiad.sync.oauth_tokens import OAuthClient, OAuthError, SourceAccessEnded

log = structlog.get_logger()

# "ended": the grant was already over (the refresh found `invalid_grant`): nothing to revoke.
RevokeResult = Literal["revoked", "ended", "failed"]


async def revoke_stored(
    client: OAuthClient,
    stored: Mapping[str, str],
    refresh: Callable[[str], Awaitable[str]],
) -> RevokeResult:
    """Revoke the access token. After a 401, refresh once (`refresh` gives the new token)."""
    source = client.source
    token = stored["access_token"]
    for attempt in (1, 2):
        try:
            await client.revoke(token)
        except OAuthError as exc:
            if exc.failure != "unauthorized" or attempt == 2:
                log.warning("oauth_revoke", source=source, result=exc.failure)
                return "failed"
            try:
                token = await refresh(token)
            except SourceAccessEnded:
                log.info("oauth_revoke", source=source, result="ended")
                return "ended"
            except Exception as refresh_exc:  # noqa: BLE001 - the log keeps the class only
                log.warning("oauth_revoke", source=source, result=type(refresh_exc).__name__)
                return "failed"
        else:
            log.info("oauth_revoke", source=source, result="revoked")
            return "revoked"
    return "failed"  # unreachable: the loop returns


async def revoke_after_replace(
    provider: OAuthProvider,
    client: OAuthClient,
    old: Mapping[str, str] | None,
    new: Mapping[str, str] | None,
) -> RevokeResult | None:
    """Revoke the old grant after the new access is saved. Never raises.

    `new` is None for a replacement with an API key: the old grant always ends. For a new
    sign-in, a provider with an account field keeps the account rule (revoke only for another
    account); other providers compare the refresh token values, in memory, and log neither.
    Returns None when no call was due.
    """
    refresh_token = (old or {}).get("refresh_token")
    if not refresh_token or provider.revoke_url is None:
        return None
    if new is not None:
        if not provider.revoke_on_replace:
            return None
        if provider.account_field:
            if old and old.get(ACCOUNT_KEY) == new.get(ACCOUNT_KEY):
                return None
        elif refresh_token == new.get("refresh_token"):
            return None
    try:
        await client.revoke(refresh_token)
    except OAuthError as exc:
        log.warning("oauth_revoke", source=client.source, result=exc.failure, on="replace")
        return "failed"
    log.info("oauth_revoke", source=client.source, result="revoked", on="replace")
    return "revoked"


def replace_warning(provider: OAuthProvider, result: RevokeResult | None) -> str | None:
    """The text for the Admin when the old grant may still be active after a replacement
    (ADR-009 item 8). None when the revoke passed or no call was due."""
    if result != "failed":
        return None
    return (
        f"AIAD saved the new access, but {provider.label} did not confirm the end of the old "
        f"one. Remove the old AIAD connection {provider.connection_place}."
    )


def removal_warning(provider: OAuthProvider, result: RevokeResult | None) -> str | None:
    """The text for the Admin when the provider may still list the AIAD connection."""
    if result in ("revoked", "ended"):
        return None
    if provider.revoke_url is None:
        return (
            f"AIAD deleted the stored access. Remove the AIAD connection "
            f"{provider.connection_place}, so {provider.label} ends it too."
        )
    return (
        f"AIAD deleted the stored access, but {provider.label} did not confirm the end of it. "
        f"Remove the AIAD connection {provider.connection_place}."
    )
