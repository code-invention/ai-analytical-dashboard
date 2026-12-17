"""Read-only HTTP client for connectors (REQ-011, REQ-067, architecture sections 5 and 8).

GET only, plus POST on paths a source documents as read-only search endpoints and on the account
report that Atlassian requires (AIAD-517); that call changes no data in Jira. Any other
method raises before a request leaves the process. The base URL is checked against the
per-source host allow-list (SSRF guard). A 429 waits `Retry-After` and retries.
"""

import ipaddress
import math
import re
from collections.abc import Awaitable, Callable, Collection, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Self
from urllib.parse import urlsplit

import httpx

from aiad.sync.budget import BudgetSnapshot, RequestBudget
from aiad.sync.oauth_tokens import BearerSource, SourceAccessEnded

# Exact host, or "*.suffix" for any subdomain.
SOURCE_HOSTS: Mapping[str, tuple[str, ...]] = {
    "moco": ("*.mocoapp.com",),
    "jira": ("*.atlassian.net",),
    "notion": ("api.notion.com",),
    "hubspot": ("api.hubapi.com",),
    "asana": ("app.asana.com",),
}
_HOST_RE = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)*")
# The Atlassian gateway is never an allowed site address. Only the factory passes it, as the
# `gateway` of a client, and only in these two forms (REQ-097).
JIRA_GATEWAY = "https://api.atlassian.com"
# An Atlassian cloud ID has the UUID form, in lower case.
_CLOUD_ID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
CLOUD_ID_RE = re.compile(_CLOUD_ID)
_GATEWAY_RE = re.compile(rf"https://api\.atlassian\.com(/ex/jira/{_CLOUD_ID})?")
REMAINING_HEADERS = ("x-ratelimit-remaining", "ratelimit-remaining")
MAX_RETRIES = 5
DEFAULT_RETRY_AFTER = 30.0


class ForbiddenMethodError(Exception):
    """A write method (or a POST outside the allow-list) was requested; nothing was sent."""


class InvalidBaseUrlError(ValueError):
    """The base URL fails the SSRF guard."""


class RateLimitedError(Exception):
    """The source kept answering 429 after MAX_RETRIES waits."""


def validate_base_url(source: str, url: str) -> str:
    """Return the URL if it is an allow-listed HTTPS host on port 443, else raise."""
    patterns = SOURCE_HOSTS.get(source)
    if patterns is None:
        raise InvalidBaseUrlError(f"unknown source {source!r}")
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError as exc:
        raise InvalidBaseUrlError("invalid port") from exc
    host = (parts.hostname or "").lower()
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise InvalidBaseUrlError("invalid host") from exc
    if not _HOST_RE.fullmatch(host):
        raise InvalidBaseUrlError("invalid host")
    if parts.scheme != "https" or port not in (None, 443) or parts.username or parts.password:
        raise InvalidBaseUrlError("base URL must be https on port 443 without credentials")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise InvalidBaseUrlError("IP literals are not allowed")
    if not any(_host_matches(host, pattern) for pattern in patterns):
        raise InvalidBaseUrlError(f"host is not allowed for {source}")
    return f"https://{host}"


def jira_gateway_url(cloud_id: str | None = None) -> str:
    """The gateway root, or the gateway with the prefix of one site; the whole ID must match."""
    if cloud_id is None:
        return JIRA_GATEWAY
    if not CLOUD_ID_RE.fullmatch(cloud_id):
        raise InvalidBaseUrlError("invalid cloud ID")
    return f"{JIRA_GATEWAY}/ex/jira/{cloud_id}"


def _host_matches(host: str, pattern: str) -> bool:
    if pattern.startswith("*."):
        suffix = pattern[1:]
        return host.endswith(suffix) and len(host) > len(suffix)
    return host == pattern


def _retry_after(headers: httpx.Headers) -> float:
    raw = headers.get("retry-after", "")
    try:
        seconds = float(raw)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(raw) - datetime.now(UTC)).total_seconds()
        except (TypeError, ValueError):
            return DEFAULT_RETRY_AFTER
    return seconds if math.isfinite(seconds) and seconds > 0 else 0.0


class SourceClient:
    def __init__(
        self,
        source: str,
        base_url: str,
        budget: RequestBudget,
        *,
        post_allowlist: Collection[str] = (),
        headers: Mapping[str, str] | None = None,
        on_budget: Callable[[BudgetSnapshot], Awaitable[None]] | None = None,
        refresh_bearer: BearerSource | None = None,
        gateway: str | None = None,
    ) -> None:
        if gateway is not None and (source != "jira" or not _GATEWAY_RE.fullmatch(gateway)):
            raise InvalidBaseUrlError("gateway is not allowed for this source")
        self.source = source
        self._refresh_bearer = refresh_bearer
        self._token: str | None = None
        # True while the token in use came from a refresh and no answer has accepted it yet.
        self._fresh = False
        self._budget = budget
        self._post_allowlist = frozenset(post_allowlist)
        self._on_budget = on_budget
        self._http = httpx.AsyncClient(
            base_url=gateway or validate_base_url(source, base_url),
            headers=dict(headers or {}),
            follow_redirects=False,
            timeout=30.0,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._http.aclose()

    async def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", path, **kwargs)

    async def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        method = method.upper()
        if method != "GET" and not (method == "POST" and path in self._post_allowlist):
            raise ForbiddenMethodError(f"{method} {path} is not allowed on source clients")
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("path must be relative to the base URL and start with one '/'")
        attempts = 0
        # The refresh after a 401 is no retry: it does not use one of the 429 attempts.
        while attempts <= MAX_RETRIES:
            if self._refresh_bearer is not None:
                if self._token is None:
                    self._use(self._refresh_bearer.held)
                self._use(await self._refresh_bearer.token())
            await self._budget.acquire()
            response = await self._http.request(method, path, **kwargs)
            self._observe(response)
            if response.status_code == 401 and self._refresh_bearer is not None:
                if self._fresh:
                    raise SourceAccessEnded("the source refused the access after a refresh")
                # OAuth access: refresh for the refused token, send the call again.
                self._use(await self._refresh_bearer.refresh(self._token or ""))
                self._fresh = True
                continue
            if response.status_code != 429:
                self._fresh = False
                await self._report()
                return response
            # A hostile or broken Retry-After must not stall the worker beyond one window.
            delay = min(_retry_after(response.headers), float(self._budget.window_seconds))
            self._budget.mark_throttled(delay)
            await self._report()
            await self._budget.pause(delay)
            await self._report()
            attempts += 1
        raise RateLimitedError(f"{self.source} still answers 429 after {MAX_RETRIES} retries")

    def _use(self, token: str) -> None:
        if token != self._token:
            self._fresh = self._token is not None
            self._token = token
            self._http.headers["Authorization"] = f"Bearer {token}"

    def _observe(self, response: httpx.Response) -> None:
        for name in REMAINING_HEADERS:
            value = response.headers.get(name, "")
            if value.isdigit():
                self._budget.observe_remaining(int(value))
                return

    async def _report(self) -> None:
        if self._on_budget is not None:
            await self._on_budget(self._budget.snapshot())
