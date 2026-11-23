"""Entra ID code flow with PKCE (MSAL, confidential client) and ID-token validation (ADR-004).

Only the claims AIAD needs leave this module. Access, refresh and ID tokens are dropped here.
"""

import asyncio
import hashlib
import hmac
from collections.abc import Callable, Mapping
from typing import Any, Protocol

import jwt
import msal
import requests
from jwt import PyJWKClient

from aiad.auth.session import Identity
from aiad.config import Settings

AUTHORITY = "https://login.microsoftonline.com"
CLOCK_LEEWAY_SECONDS = 60


class _NoTokenCache(msal.TokenCache):  # type: ignore[misc]
    """Keeps no Entra token in memory: access and refresh tokens are never stored (REQ-068)."""

    def add(self, event: Any, now: Any = None) -> None:
        return None


class LoginError(Exception):
    """The login cannot continue; the message is safe to log and never holds a token."""


class OidcProvider(Protocol):
    def start(self) -> tuple[str, dict[str, Any]]:
        """Return the Entra authorization URL and the flow state to keep until the callback."""
        ...

    async def complete(self, flow: dict[str, Any], params: Mapping[str, str]) -> Identity: ...


def validate_id_token(
    token: str, key: Any, *, issuer: str, audience: str, nonce: str
) -> dict[str, Any]:
    """Check signature, issuer, audience, expiry and nonce. Raise LoginError otherwise.

    `nonce` is the raw value from the flow. MSAL sends its SHA-256 hex digest to Entra, and
    Entra puts that digest in the ID token, so the claim is compared with the digest.
    """
    try:
        claims: dict[str, Any] = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
            leeway=CLOCK_LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "iss", "aud", "nonce", "oid"]},
        )
    except jwt.PyJWTError as error:
        raise LoginError(f"ID token rejected: {type(error).__name__}") from error
    expected = hashlib.sha256(nonce.encode("ascii")).hexdigest()
    if not hmac.compare_digest(str(claims["nonce"]), expected):
        raise LoginError("ID token rejected: nonce mismatch")
    return claims


def identity_from_claims(claims: Mapping[str, Any]) -> Identity:
    groups = claims.get("groups") or []
    email = claims.get("email") or claims.get("preferred_username") or ""
    return Identity(
        object_id=str(claims["oid"]),
        display_name=str(claims.get("name") or email),
        email=str(email),
        groups=tuple(str(g) for g in groups),
    )


HTTP_TIMEOUT_SECONDS = 10


class EntraOidc:
    def __init__(
        self,
        settings: Settings,
        key_resolver: Callable[[str], Any] | None = None,
        http_client: Any = None,
    ) -> None:
        self._settings = settings
        self._http_client = http_client
        self._app: msal.ConfidentialClientApplication | None = None
        jwks = PyJWKClient(f"{AUTHORITY}/{settings.entra_tenant_id}/discovery/v2.0/keys")
        self._resolve_key = key_resolver or (lambda t: jwks.get_signing_key_from_jwt(t).key)

    def _msal(self) -> msal.ConfidentialClientApplication:
        # MSAL reads the authority metadata when it is built, so build it on first use.
        if self._app is None:
            s = self._settings
            # MSAL ignores the timeout when an http_client is injected (tests).
            extra: dict[str, Any] = (
                {"http_client": self._http_client}
                if self._http_client is not None
                else {"timeout": HTTP_TIMEOUT_SECONDS}
            )
            self._app = msal.ConfidentialClientApplication(
                s.entra_client_id,
                client_credential=s.entra_client_secret.get_secret_value(),
                authority=f"{AUTHORITY}/{s.entra_tenant_id}",
                token_cache=_NoTokenCache(),
                **extra,
            )
        return self._app

    def start(self) -> tuple[str, dict[str, Any]]:
        try:
            flow: dict[str, Any] = self._msal().initiate_auth_code_flow(
                [], redirect_uri=self._settings.entra_redirect_uri
            )
        except (ValueError, requests.RequestException) as error:  # authority discovery failed
            raise LoginError(f"Entra metadata unavailable: {type(error).__name__}") from error
        if "auth_uri" not in flow:
            raise LoginError("Entra did not return an authorization URL")
        return str(flow["auth_uri"]), flow

    def _acquire(self, flow: dict[str, Any], params: dict[str, str]) -> Mapping[str, Any]:
        # Runs in a worker thread: building the MSAL client does network I/O on first use.
        result: Mapping[str, Any] = self._msal().acquire_token_by_auth_code_flow(flow, params)
        return result

    async def complete(self, flow: dict[str, Any], params: Mapping[str, str]) -> Identity:
        try:
            result = await asyncio.to_thread(self._acquire, flow, dict(params))
        except (ValueError, RuntimeError, requests.RequestException) as error:
            # ValueError: state mismatch; RuntimeError: MSAL nonce mismatch; RequestException: down
            raise LoginError(f"token request failed: {type(error).__name__}") from error
        id_token = result.get("id_token")
        if "error" in result or not id_token:
            raise LoginError(f"Entra returned an error: {result.get('error', 'no ID token')}")
        try:
            key = await asyncio.to_thread(self._resolve_key, id_token)
        except (
            jwt.PyJWTError,
            OSError,
            ValueError,
        ) as error:  # fetch error, unknown kid, bad header
            raise LoginError(f"signing key lookup failed: {type(error).__name__}") from error
        claims = validate_id_token(
            id_token,
            key,
            issuer=f"{AUTHORITY}/{self._settings.entra_tenant_id}/v2.0",
            audience=self._settings.entra_client_id,
            nonce=str(flow["nonce"]),
        )
        return identity_from_claims(claims)  # result (all tokens) is dropped here
