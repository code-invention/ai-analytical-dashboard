"""One connector factory per source and the worker's `open_connector` (AIAD-270, REQ-007, REQ-008).

`open_connector(tenant_id, source)` reads the credentials and the connector config in one short
tenant transaction, closes it, then builds the client and the connector. It fails closed: no
credentials, a credential that cannot be opened, a bad base URL or a bad config raises before a
request leaves the process. Only the exception class is logged, never a value (REQ-070).
"""

import base64
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.connectors.hubspot.connector import POST_ALLOWLIST as HUBSPOT_POSTS
from aiad.connectors.hubspot.connector import HubSpotConnector
from aiad.connectors.jira.connector import JiraConnector
from aiad.connectors.moco.areas import parse_areas
from aiad.connectors.moco.connector import MocoConnector
from aiad.connectors.teamos.connector import NOTION_VERSION, POST_ALLOWLIST, TeamOsConnector
from aiad.model.sync import Connector as ConnectorRow
from aiad.sync.backfill import OpenConnector
from aiad.sync.budget import RequestBudget, budget_for
from aiad.sync.connector_config import parse_config
from aiad.sync.contract import Connector
from aiad.sync.credentials import CredentialError, load_credentials, parse_key
from aiad.sync.http import SOURCE_HOSTS, SourceClient
from aiad.tenancy.worker import run_job

# Until a source documents its limits, the budget starts conservative: 30 requests a minute.
DEFAULT_LIMIT = 60
DEFAULT_WINDOW_SECONDS = 60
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


# A connector module registers one factory per source; the context manager closes its client.
ConnectorFactory = Callable[[ConnectorSetup], AbstractAsyncContextManager[Connector]]


def fixed_base_url(source: str) -> str | None:
    """Sources with one API host (Notion, HubSpot) need no base URL from the Admin."""
    host = SOURCE_HOSTS[source][0]
    return None if host.startswith("*.") else f"https://{host}"


def _secret(setup: ConnectorSetup) -> str:
    secret = setup.credentials.get("secret")
    if not secret:
        raise CredentialError("stored credentials have no secret")
    return secret


@asynccontextmanager
async def moco_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    areas = parse_areas(setup.config)  # a bad config fails here, before any request
    headers = {"Authorization": f"Token token={_secret(setup)}"}
    async with SourceClient("moco", setup.base_url, setup.budget, headers=headers) as client:
        yield MocoConnector(client, areas=areas)


@asynccontextmanager
async def jira_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    account = setup.credentials.get("account")
    if not account:
        raise CredentialError("stored credentials have no account")
    config = parse_config("jira", setup.config)
    basic = base64.b64encode(f"{account}:{_secret(setup)}".encode()).decode("ascii")
    async with SourceClient(
        "jira", setup.base_url, setup.budget, headers={"Authorization": f"Basic {basic}"}
    ) as client:
        yield JiraConnector(client, config.projects, sprint_field=config.sprintField)


@asynccontextmanager
async def notion_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    config = parse_config("notion", setup.config)
    if setup.load_excluded is None:
        raise ValueError("notion needs an excluded-pages loader")
    if setup.for_sync and not (config.projectsDatabaseId and config.clientsDatabaseId):
        raise ValueError("notion config needs both database IDs")
    headers = {"Authorization": f"Bearer {_secret(setup)}", "Notion-Version": NOTION_VERSION}
    async with SourceClient(
        "notion", setup.base_url, setup.budget, post_allowlist=POST_ALLOWLIST, headers=headers
    ) as client:
        yield TeamOsConnector(
            client,
            setup.load_excluded,
            projects_database_id=config.projectsDatabaseId or "0" * 32,
            clients_database_id=config.clientsDatabaseId or "0" * 32,
        )


@asynccontextmanager
async def hubspot_factory(setup: ConnectorSetup) -> AsyncIterator[Connector]:
    # HubSpot has no connector config; setup.config is ignored.
    headers = {"Authorization": f"Bearer {_secret(setup)}"}
    async with SourceClient(
        "hubspot", setup.base_url, setup.budget, post_allowlist=HUBSPOT_POSTS, headers=headers
    ) as client:
        yield HubSpotConnector(client)


FACTORIES: Mapping[str, ConnectorFactory] = {
    "moco": moco_factory,
    "jira": jira_factory,
    "notion": notion_factory,
    "hubspot": hubspot_factory,
}


async def load_excluded_pages(engine: AsyncEngine, tenant_id: str) -> frozenset[str]:
    """The tenant's excluded pages. Without a tenant, `run_job` raises: the run stops, it never
    reads an unfiltered list (REQ-057). Zero rows with a valid tenant is a valid empty list."""

    async def read(session: AsyncSession) -> frozenset[str]:
        return frozenset((await session.execute(_EXCLUDED)).scalars())

    return await run_job(engine, tenant_id, read)


def make_open_connector(engine: AsyncEngine, settings: Settings) -> OpenConnector:
    # One budget per (tenant, source) for the life of the process, shared by all job kinds.
    budgets: dict[tuple[str, str], RequestBudget] = {}

    @asynccontextmanager
    async def open_connector(tenant_id: str, source: str) -> AsyncIterator[Connector]:
        factory = FACTORIES.get(source)
        if factory is None:
            raise UnknownSourceError("no connector for this source")
        value = settings.credentials_encryption_key.get_secret_value()
        if not value:
            raise CredentialError("credential storage is not configured")
        key = parse_key(value)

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
        if (tenant_id, source) not in budgets:
            budgets[(tenant_id, source)] = budget_for(
                settings, limit=DEFAULT_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS
            )
        budget = budgets[(tenant_id, source)]
        setup = ConnectorSetup(
            source,
            fixed_base_url(source) or str(config.get("baseUrl", "")),
            credentials,
            budget,
            config,
            lambda: load_excluded_pages(engine, tenant_id),
        )
        async with factory(setup) as connector:
            yield connector

    return open_connector
