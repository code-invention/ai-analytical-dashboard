"""CSRF double-submit token bound to the session, plus the Origin allow-list (REQ-068, ADR-004).

The token is `nonce.mac`; the MAC covers the session hash, so a token from one session fails on
another. The same value travels in a cookie and in the X-CSRF-Token header; both must match.
"""

import hashlib
import hmac
import secrets
from urllib.parse import urlsplit

from fastapi import Request

CSRF_COOKIE = "__Host-aiad_csrf"
CSRF_HEADER = "X-CSRF-Token"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _mac(secret: str, session_hash: bytes, nonce: str) -> str:
    return hmac.new(secret.encode(), session_hash + nonce.encode(), hashlib.sha256).hexdigest()


def issue_token(secret: str, session_hash: bytes) -> str:
    nonce = secrets.token_urlsafe(16)
    return f"{nonce}.{_mac(secret, session_hash, nonce)}"


def token_is_valid(secret: str, session_hash: bytes, token: str) -> bool:
    nonce, _, mac = token.partition(".")
    return bool(nonce) and hmac.compare_digest(
        _mac(secret, session_hash, nonce).encode(), mac.encode()
    )


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def csrf_violation(
    request: Request, secret: str, session_hash: bytes, allowed_origin: str
) -> str | None:
    """Return why a state-changing request is rejected, or None when it passes."""
    if request.method not in UNSAFE_METHODS:
        return None
    if not allowed_origin or request.headers.get("origin") != allowed_origin:
        return "The Origin header is missing or not allowed."
    header = request.headers.get(CSRF_HEADER, "")
    cookie = request.cookies.get(CSRF_COOKIE, "")
    if not header or not hmac.compare_digest(header.encode(), cookie.encode()):
        return "The CSRF token is missing or does not match."
    if not token_is_valid(secret, session_hash, header):
        return "The CSRF token is not valid for this session."
    return None
