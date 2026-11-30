"""Admin connector credential API (AIAD-131, REQ-002, REQ-070, ADR-009).

The API stores credentials encrypted and never returns them. `POST .../test` opens the
stored credentials in memory, runs `test_connection()` and returns a fixed message: an
exception text could echo a request and with it a secret, so only the class name is shown.
"""

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

import structlog
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.config import Settings
from aiad.model.sync import Connector as ConnectorRow
from aiad.model.sync import ConnectorCredential
from aiad.sync.backfill import BACKFILL, parse_quiet_hours, queue_backfill
from aiad.sync.budget import RequestBudget, budget_for
from aiad.sync.contract import Connector
from aiad.sync.credentials import CredentialError, load_credentials, parse_key, save_credentials
from aiad.sync.http import SOURCE_HOSTS, InvalidBaseUrlError, RateLimitedError, validate_base_url
from aiad.sync.queue import Lane, enqueue
from aiad.sync.scheduler import INCREMENTAL, RECONCILE
from aiad.tenancy.context import tenant_session
from aiad.tenancy.deps import TenantSession

log = structlog.get_logger()

# Until a source documents its limits, the budget starts conservative: 30 requests a minute.
DEFAULT_LIMIT = 60
DEFAULT_WINDOW_SECONDS = 60
NOT_CONFIGURED = "Credential storage is not configured."


@dataclass(frozen=True)
class ConnectorSetup:
    source: str
    base_url: str
    credentials: Mapping[str, str]
    budget: RequestBudget


# A connector module registers one factory per source; the context manager closes its client.
ConnectorFactory = Callable[[ConnectorSetup], AbstractAsyncContextManager[Connector]]

router = APIRouter(prefix="/api/admin/connectors", tags=["admin-connectors"])


class CredentialsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseUrl: str | None = Field(None, max_length=2048)  # noqa: N815
    secret: SecretStr = Field(min_length=1, max_length=4096)
    account: str | None = Field(None, max_length=256)


# The API names TeamOS "teamos" (OpenAPI SourceName); the connector and the tables say "notion".
API_TO_INTERNAL = {"teamos": "notion"}
INTERNAL_TO_API = {v: k for k, v in API_TO_INTERNAL.items()}
API_SOURCES = tuple(INTERNAL_TO_API.get(s, s) for s in SOURCE_HOSTS)


def _known_source(source: str) -> str:
    """Return the internal source name for an API source name, or answer 404."""
    if source not in API_SOURCES:
        raise HTTPException(status_code=404, detail="Unknown source.")
    return API_TO_INTERNAL.get(source, source)


def _fixed_base_url(source: str) -> str | None:
    """Sources with one API host (Notion, HubSpot) need no base URL from the Admin."""
    host = SOURCE_HOSTS[source][0]
    return None if host.startswith("*.") else f"https://{host}"


def _key(settings: Settings) -> bytes | None:
    value = settings.credentials_encryption_key.get_secret_value()
    return parse_key(value) if value else None


@router.get("")
async def list_connectors(context: AdminContext, session: TenantSession) -> list[dict[str, Any]]:
    tenant = context.tenant_id
    rows = (
        await session.execute(select(ConnectorRow).where(ConnectorRow.tenant_id == tenant))
    ).scalars()
    by_source = {row.source: row for row in rows}
    with_secret = set(
        (
            await session.execute(
                select(ConnectorCredential.source).where(ConnectorCredential.tenant_id == tenant)
            )
        ).scalars()
    )
    # Only fields that are safe to show; credentials and the stored config stay in the database.
    return [
        {
            "source": INTERNAL_TO_API.get(source, source),
            "enabled": by_source[source].enabled if source in by_source else False,
            "hasCredentials": source in with_secret,
            "filters": by_source[source].filters if source in by_source else {},
        }
        for source in SOURCE_HOSTS
    ]


@router.put("/{source}/credentials", status_code=status.HTTP_204_NO_CONTENT)
async def put_credentials(
    source: str,
    body: CredentialsBody,
    request: Request,
    context: AdminContext,
    session: TenantSession,
) -> Response:
    source = _known_source(source)
    path = request.url.path
    key = _key(request.app.state.settings)
    if key is None:
        return problem(503, "Not configured", NOT_CONFIGURED, path)
    if _fixed_base_url(source) is None:
        try:
            base_url = validate_base_url(source, body.baseUrl or "")
        except InvalidBaseUrlError:
            return problem(422, "Invalid base URL", "The base URL is not allowed here.", path)
        # The URL is not a secret: it lives in the connector config, in plain text.
        stmt = insert(ConnectorRow).values(
            tenant_id=context.tenant_id, source=source, config={"baseUrl": base_url}
        )
        merged = ConnectorRow.config.op("||")(stmt.excluded.config)
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=["tenant_id", "source"],
                set_={"config": merged, "updated_at": func.now()},
            )
        )
    values = {"secret": body.secret.get_secret_value()}
    if body.account:
        values["account"] = body.account
    await save_credentials(session, key, context.tenant_id, source, values)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{source}/test")
async def test_connector(source: str, request: Request, context: AdminContext) -> Response:
    source = _known_source(source)
    state = request.app.state
    settings: Settings = state.settings
    path = request.url.path
    key = _key(settings)
    if key is None:
        return problem(503, "Not configured", NOT_CONFIGURED, path)
    factory: ConnectorFactory | None = state.connector_factories.get(source)
    if factory is None:
        return problem(501, "Not implemented", "No connector exists for this source yet.", path)
    engine: AsyncEngine = state.engine
    # Read in a short transaction; the network call below holds no database connection.
    async with tenant_session(engine, context) as session:
        try:
            credentials = await load_credentials(session, key, context.tenant_id, source)
        except CredentialError:
            return JSONResponse(
                {"ok": False, "message": "The stored credentials cannot be read. Save them again."}
            )
        config = (
            await session.execute(
                select(ConnectorRow.config).where(
                    ConnectorRow.tenant_id == context.tenant_id, ConnectorRow.source == source
                )
            )
        ).scalar_one_or_none()
    if credentials is None:
        return problem(409, "No credentials", "Save credentials for this source first.", path)
    base_url = _fixed_base_url(source) or (config or {}).get("baseUrl", "")
    # One budget per (tenant, source) in this API process; the worker keeps its own.
    budgets: dict[tuple[str, str], RequestBudget] = state.budgets
    budget = budgets.setdefault(
        (context.tenant_id, source),
        budget_for(settings, limit=DEFAULT_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS),
    )
    try:
        async with factory(ConnectorSetup(source, base_url, credentials, budget)) as connector:
            ok = await connector.test_connection()
    except RateLimitedError:
        # Retry later, not a failed run (REQ-011).
        return JSONResponse(
            {"ok": False, "retryLater": True, "message": "The source limits requests. Try later."}
        )
    except Exception as exc:  # noqa: BLE001 - any failure is a failed test; only the class shows
        log.warning("connector_test_failed", source=source, error_type=type(exc).__name__)
        message = f"The connection failed ({type(exc).__name__})."
        return JSONResponse({"ok": False, "message": message})
    message = "Connected." if ok else "The source rejected the credentials."
    return JSONResponse({"ok": ok, "message": message})


class SyncBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["backfill", "incremental", "reconcile"] = "backfill"


# Same job kinds, lanes and dedupe keys as the scheduler, so a manual run never doubles one.
SYNC_JOBS: dict[str, tuple[str, Lane]] = {
    "backfill": (BACKFILL, "low"),
    "incremental": (INCREMENTAL, "high"),
    "reconcile": (RECONCILE, "high"),
}


@router.post("/{source}/sync", status_code=status.HTTP_202_ACCEPTED)
async def queue_sync(
    source: str, body: SyncBody, request: Request, context: AdminContext, session: TenantSession
) -> Response:
    """Queue a run. A backfill waits for the end of business hours (BACKFILL_QUIET_HOURS)."""
    source = _known_source(source)
    tenant = context.tenant_id
    has_credentials = (
        await session.execute(
            select(ConnectorCredential.source).where(
                ConnectorCredential.tenant_id == tenant, ConnectorCredential.source == source
            )
        )
    ).first()
    if has_credentials is None:
        return problem(
            409, "No credentials", "Save credentials for this source first.", request.url.path
        )
    if body.kind == "backfill":
        window = parse_quiet_hours(request.app.state.settings.backfill_quiet_hours)
        queued = await queue_backfill(session, tenant, source, datetime.now(UTC), window)
    else:
        kind, lane = SYNC_JOBS[body.kind]
        queued = await enqueue(
            session,
            tenant,
            kind,
            lane,
            payload={"source": source},
            dedupe_key=f"{body.kind}:{source}",
        )
    return JSONResponse({"queued": queued}, status_code=status.HTTP_202_ACCEPTED)
