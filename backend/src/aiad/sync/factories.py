"""One connector factory per source and the worker's `open_connector` (AIAD-270, REQ-007, REQ-008).

`open_connector(tenant_id, source)` reads the credentials and the connector config in one short
tenant transaction, closes it, then builds the client and the connector. It fails closed: no
credentials, a credential that cannot be opened, a bad base URL or a bad config raises before a
request leaves the process. Only the exception class is logged, never a value (REQ-070).
"""

import base64
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.connectors.asana.connector import AsanaConnector
from aiad.connectors.hubspot.connector import POST_ALLOWLIST as HUBSPOT_POSTS
from aiad.connectors.hubspot.connector import HubSpotConnector
from aiad.connectors.jira.connector import JiraConnector
from aiad.connectors.moco.areas import parse_areas
from aiad.connectors.moco.connector import MocoConnector
from aiad.connectors.teamos.connector import NOTION_VERSION, POST_ALLOWLIST, TeamOsConnector
from aiad.model.sync import Connector as ConnectorRow
from aiad.sync.backfill import OpenConnector
from aiad.sync.budget import BudgetSnapshot, RequestBudget, budget_for, save_budget
from aiad.sync.connector_config import parse_config
from aiad.sync.contract import Connector
from aiad.sync.credentials import CredentialError, load_credentials, parse_key, unseal
from aiad.sync.http import (
    SOURCE_HOSTS,
    InvalidBaseUrlError,
    SourceClient,
    jira_gateway_url,
    validate_base_url,
)
from aiad.sync.oauth_tokens import BearerSource, OAuthAccess, OAuthClient
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import run_job

# Until a source documents its limits, the budget starts conservative: 30 requests a minute.
DEFAULT_LIMIT = 60
DEFAULT_WINDOW_SECONDS = 60
BUDGET_SAVE_INTERVAL_SECONDS = 5
logger = structlog.get_logger()
_EXCLUDED = text("SELECT page_id FROM app.excluded_page")


class UnknownSourceError(ValueError):
    """No connector exists for this source."""


@dataclass(frozen=True)
class ConnectorSetup:
    source: str
    base_url: str
    credentials: Mapping[str, str]
    budget: RequestBudget
    config: Mapping[str, Any] = field(default_factory=dict)
    load_excluded: Callable[[], Awaitable[Collection[str]]] | None = None
    # A test-connection needs no database IDs; a sync does.
    for_sync: bool = True
    on_budget: Callable[[BudgetSnapshot], Awaitable[None]] | None = None
    # OAuth access: gives a new bearer token after a 401 (AIAD-384).
    refresh_bearer: BearerSource | None = None


# A connector module registers one factory per source; the context manager closes its client.
ConnectorFactory = Callable[[ConnectorSetup], AbstractAsyncContextManager[Connector]]


def fixed_base_url(source: str) -> str | None:
    """Sources with one API host (Notion, HubSpot) need no base URL from the Admin."""
    host = SOURCE_HOSTS[source][0]
    return None if host.startswith("*.") else f"https://{host}"


def _secret(setup: ConnectorSetup) -> str:
    secret = setup.credentials.get("secret") or setup.credentials.get("access_token")
    if not secret:
        raise CredentialError("stored credentials have no secret")
    return secret


@asynccontextmanager
async def moco_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    areas = parse_areas(setup.config)  # a bad config fails here, before any request
    headers = {"Authorization": f"Token token={_secret(setup)}"}
    async with SourceClient(
        "moco", setup.base_url, setup.budget, headers=headers, on_budget=setup.on_budget
    ) as client:
        yield MocoConnector(client, areas=areas)


@asynccontextmanager
async def jira_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    config = parse_config("jira", setup.config)
    gateway: str | None = None
    if setup.refresh_bearer is not None:  # OAuth access: the client sets the Bearer header
        if not config.cloudId:  # fail closed: no site chosen yet
            raise ValueError("jira config needs the cloud ID for an OAuth access")
        gateway = jira_gateway_url(config.cloudId)
        headers = {"Authorization": f"Bearer {setup.refresh_bearer.held}"}
    else:
        account = setup.credentials.get("account")
        if not account:
            raise CredentialError("stored credentials have no account")
        basic = base64.b64encode(f"{account}:{_secret(setup)}".encode()).decode("ascii")
        headers = {"Authorization": f"Basic {basic}"}
    async with SourceClient(
        "jira",
        setup.base_url,
        setup.budget,
        headers=headers,
        on_budget=setup.on_budget,
        refresh_bearer=setup.refresh_bearer,
        gateway=gateway,
    ) as client:
        yield JiraConnector(client, config.projects, sprint_field=config.sprintField)


async def jira_sites(
    budget: RequestBudget, *, token: str | None = None, bearer: BearerSource | None = None
) -> list[tuple[str, str]]:
    """The Jira sites an OAuth access covers: (cloud ID, site address), read live (REQ-097).

    An entry with a bad ID or an address outside `*.atlassian.net` is dropped, so only a value
    that can go into a path or the config leaves this function. Names and avatars are ignored."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with SourceClient(
        "jira",
        "",
        budget,
        headers=headers,
        refresh_bearer=bearer,
        gateway=jira_gateway_url(),
    ) as client:
        response = await client.get("/oauth/token/accessible-resources")
    response.raise_for_status()
    sites: list[tuple[str, str]] = []
    for row in response.json():
        try:
            jira_gateway_url(row["id"])  # the form check of the whole ID
            sites.append((row["id"], validate_base_url("jira", row["url"])))
        except (InvalidBaseUrlError, KeyError, TypeError, AttributeError):
            continue
    return list(dict.fromkeys(sites))


@asynccontextmanager
async def notion_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    config = parse_config("notion", setup.config)
    if setup.load_excluded is None:
        raise ValueError("notion needs an excluded-pages loader")
    if setup.for_sync and not config.projectsDatabaseId:
        raise ValueError("notion config needs the projects database ID")
    headers = {"Authorization": f"Bearer {_secret(setup)}", "Notion-Version": NOTION_VERSION}
    async with SourceClient(
        "notion",
        setup.base_url,
        setup.budget,
        post_allowlist=POST_ALLOWLIST,
        headers=headers,
        on_budget=setup.on_budget,
        refresh_bearer=setup.refresh_bearer,
    ) as client:
        yield TeamOsConnector(
            client,
            setup.load_excluded,
            projects_database_id=config.projectsDatabaseId or "0" * 32,
            check_projects_database=bool(config.projectsDatabaseId),
            clients_database_id=config.clientsDatabaseId,
            client_property=config.clientProperty,
        )


@asynccontextmanager
async def hubspot_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    # HubSpot has no connector config; setup.config is ignored.
    headers = {"Authorization": f"Bearer {_secret(setup)}"}
    async with SourceClient(
        "hubspot",
        setup.base_url,
        setup.budget,
        post_allowlist=HUBSPOT_POSTS,
        headers=headers,
        on_budget=setup.on_budget,
        refresh_bearer=setup.refresh_bearer,
    ) as client:
        yield HubSpotConnector(client, oauth=setup.refresh_bearer is not None)


@asynccontextmanager
async def asana_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    config = parse_config("asana", setup.config)
    headers = {"Authorization": f"Bearer {_secret(setup)}"}
    async with SourceClient(
        "asana",
        setup.base_url,
        setup.budget,
        headers=headers,
        on_budget=setup.on_budget,
        refresh_bearer=setup.refresh_bearer,
    ) as client:
        yield AsanaConnector(client, workspace_gid=config.workspaceGid, projects=config.projects)


@asynccontextmanager
async def asana_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    config = parse_config("asana", setup.config)
    headers = {"Authorization": f"Bearer {_secret(setup)}"}
    async with SourceClient(
        "asana",
        setup.base_url,
        setup.budget,
        headers=headers,
        on_budget=setup.on_budget,
        refresh_bearer=setup.refresh_bearer,
    ) as client:
        yield AsanaConnector(client, workspace_gid=config.workspaceGid, projects=config.projects)


FACTORIES: Mapping[str, ConnectorFactory] = {
    "moco": moco_factory,
    "jira": jira_factory,
    "notion": notion_factory,
    "hubspot": hubspot_factory,
    "asana": asana_factory,
}


async def load_excluded_pages(engine: AsyncEngine, tenant_id: str) -> frozenset[str]:
    """The tenant's excluded pages. Without a tenant, `run_job` raises: the run stops, it never
    reads an unfiltered list (REQ-057). Zero rows with a valid tenant is a valid empty list."""

    async def read(session: AsyncSession) -> frozenset[str]:
        return frozenset((await session.execute(_EXCLUDED)).scalars())

    return await run_job(engine, tenant_id, read)


def _secret_key(settings: Settings) -> bytes:
    value = settings.credentials_encryption_key.get_secret_value()
    if not value:
        raise CredentialError("credential storage is not configured")
    return parse_key(value)


@asynccontextmanager
async def _open(
    settings: Settings,
    budgets: dict[tuple[str, str], RequestBudget],
    setup: tuple[str, str, Mapping[str, str], Mapping[str, Any]],
    load_excluded: Callable[[], Awaitable[Collection[str]]],
    on_budget: Callable[[BudgetSnapshot], Awaitable[None]] | None = None,
    refresh_bearer: BearerSource | None = None,
) -> AsyncIterator[Connector]:
    """The build step after the credential read; the worker and the agent share it."""
    tenant_id, source, credentials, config = setup
    factory = FACTORIES.get(source)
    if factory is None:
        raise UnknownSourceError("no connector for this source")
    if (tenant_id, source) not in budgets:
        budgets[(tenant_id, source)] = budget_for(
            settings, limit=DEFAULT_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS
        )
    base_url = fixed_base_url(source) or str(config.get("baseUrl", ""))
    connector_setup = ConnectorSetup(
        source,
        base_url,
        credentials,
        budgets[(tenant_id, source)],
        config,
        load_excluded,
        on_budget=on_budget,
        refresh_bearer=refresh_bearer,
    )
    async with factory(connector_setup) as connector:
        yield connector


class _BudgetSaver:
    """Saves the budget of one (tenant, source) at most every BUDGET_SAVE_INTERVAL_SECONDS, and at
    once when a 429 wait starts or ends. A failed save never fails the run."""

    def __init__(
        self, engine: AsyncEngine, tenant_id: str, source: str, now: Callable[[], float]
    ) -> None:
        self._engine, self._tenant_id, self._source, self._now = engine, tenant_id, source, now
        self._last_at: float | None = None
        self._was_throttled = False

    async def on_budget(self, snapshot: BudgetSnapshot) -> None:
        now = self._now()
        throttled = snapshot.throttled_until is not None
        due = self._last_at is None or now - self._last_at >= BUDGET_SAVE_INTERVAL_SECONDS
        if due or throttled != self._was_throttled:
            self._was_throttled = throttled
            await self.save(snapshot)

    async def save(self, snapshot: BudgetSnapshot) -> None:
        self._last_at = self._now()
        try:
            await save_budget(self._engine, self._tenant_id, self._source, snapshot)
        except Exception as exc:
            logger.warning("budget_save_failed", error=type(exc).__name__)


def oauth_access(
    engine: AsyncEngine,
    settings: Settings,
    key: bytes,
    tenant_id: str,
    source: str,
    credentials: Mapping[str, str],
    *,
    oauth_client: OAuthClient | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    context: TenantContext | None = None,
) -> OAuthAccess | None:
    """The one OAuth access of stored credentials with a refresh token; None for an API key.

    Without `context` it refreshes as the worker; an API caller passes its own tenant context."""
    if "refresh_token" not in credentials:
        return None
    client = oauth_client or OAuthClient(settings, source)
    return OAuthAccess(engine, key, client, tenant_id, credentials, now, context=context)


def make_open_connector(
    engine: AsyncEngine,
    settings: Settings,
    *,
    monotonic: Callable[[], float] = time.monotonic,
    oauth_client: OAuthClient | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> OpenConnector:
    # One budget per (tenant, source) for the life of the process, shared by all job kinds.
    budgets: dict[tuple[str, str], RequestBudget] = {}

    @asynccontextmanager
    async def open_connector(tenant_id: str, source: str) -> AsyncIterator[Connector]:
        if source not in FACTORIES:
            raise UnknownSourceError("no connector for this source")
        key = _secret_key(settings)

        async def read(session: AsyncSession) -> tuple[Mapping[str, str] | None, Mapping[str, Any]]:
            credentials = await load_credentials(session, key, tenant_id, source)
            config = await session.scalar(
                select(ConnectorRow.config).where(
                    ConnectorRow.tenant_id == tenant_id, ConnectorRow.source == source
                )
            )
            return credentials, config or {}

        credentials, config = await run_job(engine, tenant_id, read)
        if credentials is None:
            raise CredentialError("no credentials stored for this source")
        setup = (tenant_id, source, credentials, config)
        refresh_bearer = oauth_access(
            engine,
            settings,
            key,
            tenant_id,
            source,
            credentials,
            oauth_client=oauth_client,
            now=now,
        )
        saver = _BudgetSaver(engine, tenant_id, source, monotonic)
        try:
            async with _open(
                settings,
                budgets,
                setup,
                lambda: load_excluded_pages(engine, tenant_id),
                saver.on_budget,
                refresh_bearer,
            ) as connector:
                yield connector
        finally:
            await saver.save(budgets[(tenant_id, source)].snapshot())

    return open_connector


# Agent lookups run as aiad_app in a Management session. The credential comes from the
# SECURITY DEFINER function of migration 0033, never from the table (AIAD-304).
_AGENT_CREDENTIAL = text("SELECT app.agent_source_credential(:source)")


def make_agent_open_connector(
    engine: AsyncEngine,
    settings: Settings,
    *,
    oauth_client: OAuthClient | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Callable[[TenantContext], OpenConnector]:
    """Bind the connector opener to one chat session's context. The request budgets live as long
    as the returned callable, so one process-wide instance keeps the per-source limits.

    An OAuth access refreshes under the shared lock with the session's own context (AIAD-468)."""
    budgets: dict[tuple[str, str], RequestBudget] = {}

    def bind(context: TenantContext) -> OpenConnector:
        @asynccontextmanager
        async def open_connector(tenant_id: str, source: str) -> AsyncIterator[Connector]:
            if tenant_id != context.tenant_id:
                raise CredentialError("tenant does not match the session")
            key = _secret_key(settings)
            async with tenant_session(engine, context) as session:
                blob = (await session.execute(_AGENT_CREDENTIAL, {"source": source})).scalar_one()
                if blob is None:
                    raise CredentialError("no credentials stored for this source")
                credentials = unseal(key, tenant_id, source, bytes(blob))
                config = await session.scalar(
                    select(ConnectorRow.config).where(
                        ConnectorRow.tenant_id == tenant_id, ConnectorRow.source == source
                    )
                )
                excluded = frozenset((await session.execute(_EXCLUDED)).scalars())

            async def load_excluded() -> Collection[str]:
                return excluded

            setup = (tenant_id, source, credentials, config or {})
            refresh_bearer = oauth_access(
                engine,
                settings,
                key,
                tenant_id,
                source,
                credentials,
                oauth_client=oauth_client,
                now=now,
                context=context,
            )
            async with _open(
                settings, budgets, setup, load_excluded, refresh_bearer=refresh_bearer
            ) as connector:
                yield connector

        return open_connector

    return bind
