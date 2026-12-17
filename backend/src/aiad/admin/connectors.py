"""Admin connector credential API (AIAD-131, REQ-002, REQ-070, ADR-009).

The API stores credentials encrypted and never returns them. `POST .../test` opens the
stored credentials in memory, runs `check_access()` and returns a failure class with a fixed
message from `access_messages`: an exception text could echo a request and with it a secret.
"""

import asyncio
import re
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

import structlog
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.admin.access_messages import ACCESS_ENDED_MESSAGES, LINK_FAILURES, message_for
from aiad.admin.audit import record_admin_change
from aiad.admin.excluded_pages import normalize_page_id
from aiad.admin.sync_overview import (
    API_TO_INTERNAL,
    INTERNAL_TO_API,
    OFFERED_SOURCES,
    source_overview,
)
from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.config import Settings
from aiad.connectors.jira.mapping import is_excluded
from aiad.model.sync import Connector as ConnectorRow
from aiad.model.sync import ConnectorCredential, SyncRun
from aiad.sync.access_check import AccessCheck
from aiad.sync.backfill import (
    BACKFILL,
    TIMEZONE,
    first_import_done,
    parse_quiet_hours,
    preferred_start,
    queue_backfill,
    start_backfill_now,
)
from aiad.sync.budget import RequestBudget, budget_for
from aiad.sync.connector_config import (
    PAUSED_KEY,
    jira_site_changes,
    parse_config,
    source_paused,
)
from aiad.sync.credentials import CredentialError, load_credentials, parse_key, save_credentials
from aiad.sync.factories import (
    DEFAULT_LIMIT,
    DEFAULT_WINDOW_SECONDS,
    ConnectorFactory,
    ConnectorSetup,
    fixed_base_url,
    jira_sites,
    load_excluded_pages,
    oauth_access,
)
from aiad.sync.http import (
    CLOUD_ID_RE,
    SOURCE_HOSTS,
    InvalidBaseUrlError,
    RateLimitedError,
    validate_base_url,
)
from aiad.sync.oauth_providers import PROVIDERS
from aiad.sync.oauth_revoke import (
    removal_warning,
    replace_warning,
    revoke_after_replace,
    revoke_stored,
)
from aiad.sync.oauth_tokens import (
    OAuthClient,
    OAuthClientRejected,
    SourceAccessEnded,
    oauth_configured,
    refresh_stored_access,
)
from aiad.sync.queue import Lane, enqueue
from aiad.sync.scheduler import INCREMENTAL, RECONCILE
from aiad.tenancy.context import tenant_session
from aiad.tenancy.deps import TenantSession

log = structlog.get_logger()

NOT_CONFIGURED = "Credential storage is not configured."
PAUSED_DETAIL = "The source is paused. Resume the sync first."


router = APIRouter(prefix="/api/admin/connectors", tags=["admin-connectors"])


# The API names TeamOS "teamos" (OpenAPI SourceName); the connector and the tables say "notion".
API_SOURCES = tuple(INTERNAL_TO_API.get(s, s) for s in OFFERED_SOURCES)


def _known_source(source: str) -> str:
    """Return the internal source name for an API source name, or answer 404."""
    if source not in API_SOURCES:
        raise HTTPException(status_code=404, detail="Unknown source.")
    return API_TO_INTERNAL.get(source, source)


def _key(settings: Settings) -> bytes | None:
    value = settings.credentials_encryption_key.get_secret_value()
    return parse_key(value) if value else None


def _filters(source: str, config: dict[str, Any]) -> dict[str, Any]:
    """The saved selection only: `baseUrl` and `areas` never leave the database."""
    return {k: v for k, v in config.items() if k in CONFIG_KEYS.get(source, frozenset())}


@router.get("")
async def list_connectors(
    request: Request, context: AdminContext, session: TenantSession
) -> list[dict[str, Any]]:
    tenant = context.tenant_id
    rows = (
        await session.execute(select(ConnectorRow).where(ConnectorRow.tenant_id == tenant))
    ).scalars()
    by_source = {row.source: row for row in rows}
    access_kind = dict(
        (
            await session.execute(
                select(ConnectorCredential.source, ConnectorCredential.kind).where(
                    ConnectorCredential.tenant_id == tenant
                )
            )
        ).all()
    )
    settings = request.app.state.settings
    overview = await source_overview(session, tenant)
    paused = {s: bool(by_source[s].config.get("paused")) for s in by_source}
    # Only fields that are safe to show; credentials and the stored config stay in the database.
    return [
        {
            "source": INTERNAL_TO_API.get(source, source),
            "enabled": by_source[source].enabled if source in by_source else False,
            "hasCredentials": source in access_kind,
            "accessKind": access_kind.get(source),
            "oauthAvailable": source in PROVIDERS and oauth_configured(settings, source),
            "filters": _filters(source, by_source[source].config) if source in by_source else {},
            "paused": paused.get(source, False),
            **overview[source],
        }
        for source in OFFERED_SOURCES
    ]


async def _connector_setup(
    request: Request,
    context: AdminContext,
    source: str,
    unsaved: tuple[dict[str, str], str] | None = None,
) -> tuple[ConnectorFactory, ConnectorSetup] | Response:
    """Factory and setup from the stored credentials, or the problem response to return.

    `unsaved` is (credentials, base URL) from the request: they stay in memory (AIAD-370).
    """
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
    # Read in a short transaction; the network call of the caller holds no database connection.
    async with tenant_session(engine, context) as session:
        credentials: dict[str, str] | None
        if unsaved is not None:
            credentials = unsaved[0]
        else:
            try:
                credentials = await load_credentials(session, key, context.tenant_id, source)
            except CredentialError:
                return _result(source, AccessCheck(False, "access_rejected", None, ()))
        config = (
            await session.execute(
                select(ConnectorRow.config).where(
                    ConnectorRow.tenant_id == context.tenant_id, ConnectorRow.source == source
                )
            )
        ).scalar_one_or_none()
    if credentials is None:
        return problem(409, "No credentials", "Save credentials for this source first.", path)
    base_url = (
        fixed_base_url(source)
        or (unsaved[1] if unsaved else None)
        or (config or {}).get("baseUrl", "")
    )
    # One budget per (tenant, source) in this API process; the worker keeps its own.
    budgets: dict[tuple[str, str], RequestBudget] = state.budgets
    budget = budgets.setdefault(
        (context.tenant_id, source),
        budget_for(settings, limit=DEFAULT_LIMIT, window_seconds=DEFAULT_WINDOW_SECONDS),
    )
    setup = ConnectorSetup(
        source,
        base_url,
        credentials,
        budget,
        config or {},
        lambda: load_excluded_pages(engine, context.tenant_id),
        for_sync=False,
        # A stored OAuth access refreshes under the shared lock; a pasted key never does.
        refresh_bearer=None
        if unsaved is not None
        else oauth_access(
            engine,
            settings,
            key,
            context.tenant_id,
            source,
            credentials,
            oauth_client=getattr(state, "oauth_clients", {}).get(source),
            context=context,
        ),
    )
    return factory, setup


# The whole test, in seconds (REQ-090 proposes 20). A slow source must not hold the request.
TEST_TIMEOUT_SECONDS = 20


def _result(
    source: str, check: AccessCheck, error_type: str | None = None, warning: str | None = None
) -> JSONResponse:
    # One event per test: the source and the class, plus the exception class if one was raised.
    log.info(
        "connector_test", source=source, failure_class=check.failure_class, error_type=error_type
    )
    return JSONResponse(
        {
            "ok": check.ok,
            "failureClass": check.failure_class,
            "entity": check.entity,
            "message": message_for(INTERNAL_TO_API.get(source, source), check),
            "readable": list(check.readable),
            # Only after a replacement whose revoke of the old OAuth grant failed (AIAD-469).
            **({"warning": warning} if warning else {}),
        }
    )


@router.post("/{source}/test")
async def test_connector(source: str, request: Request, context: AdminContext) -> Response:
    source = _known_source(source)
    prepared = await _connector_setup(request, context, source)
    if isinstance(prepared, Response):
        return prepared
    check, error_type = await _run_check(*prepared)
    return _result(source, check, error_type)


async def _run_check(
    factory: ConnectorFactory, setup: ConnectorSetup
) -> tuple[AccessCheck, str | None]:
    """The access check under the time limit; a raised error is a failed test."""
    try:
        async with factory(setup) as connector:
            return await asyncio.wait_for(connector.check_access(), TEST_TIMEOUT_SECONDS), None
    except TimeoutError:
        return AccessCheck(False, "timeout", None, ()), None
    except InvalidBaseUrlError:  # the SSRF guard refused the address
        return AccessCheck(False, "address_not_found", None, ()), None
    except SourceAccessEnded:  # the refresh failed: the Admin must connect again (REQ-090)
        return AccessCheck(False, "access_ended", None, ()), None
    except OAuthClientRejected:
        return AccessCheck(False, "access_rejected", None, ()), None
    except Exception as exc:  # noqa: BLE001 - any failure is a failed test; only the class shows
        return AccessCheck(False, "unreachable", None, ()), type(exc).__name__


class ConnectBody(BaseModel):
    """Fields stay optional here: the form check names each wrong field in plain language."""

    model_config = ConfigDict(extra="forbid")

    baseUrl: str | None = Field(None, max_length=2048)  # noqa: N815
    secret: SecretStr = Field(SecretStr(""), max_length=4096)
    account: str | None = Field(None, max_length=256)


_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _trimmed_secret(body: ConnectBody) -> str:
    # A pasted key often has a space or line break; the test and the store use the trimmed value.
    return body.secret.get_secret_value().strip()


def _form_errors(source: str, body: ConnectBody) -> tuple[list[dict[str, str]], str]:
    """The form errors, plain language, and the checked base URL ("" for a fixed host)."""
    errors: list[dict[str, str]] = []
    base_url = ""
    if not _trimmed_secret(body):
        errors.append({"field": "secret", "message": "Enter the key or token."})
    if fixed_base_url(source) is None:
        raw = (body.baseUrl or "").strip()
        try:
            base_url = validate_base_url(source, raw if "://" in raw else f"https://{raw}")
        except InvalidBaseUrlError:
            suffix = SOURCE_HOSTS[source][0][1:]
            errors.append({"field": "baseUrl", "message": f"Enter the address as <name>{suffix}."})
    if source == "asana":
        # Asana has one fixed host and a token that names its own account.
        for field, label in (("baseUrl", "an address"), ("account", "an account")):
            if getattr(body, field) is not None:
                errors.append({"field": field, "message": f"Asana needs {label}: remove it."})
    if source == "jira" and not _EMAIL.fullmatch((body.account or "").strip()):
        errors.append({"field": "account", "message": "Enter the email of the service user."})
    return errors, base_url


@router.post("/{source}/connect")
async def connect_connector(
    source: str, body: ConnectBody, request: Request, context: AdminContext
) -> Response:
    """Test the unsaved access in memory; store it only after a pass (REQ-089)."""
    source = _known_source(source)
    errors, base_url = _form_errors(source, body)
    if errors:
        return JSONResponse(
            {"title": "Invalid access", "status": 422, "errors": errors}, status_code=422
        )
    credentials = {"secret": _trimmed_secret(body)}
    if source == "jira":
        credentials["account"] = (body.account or "").strip()
    prepared = await _connector_setup(request, context, source, (credentials, base_url))
    if isinstance(prepared, Response):
        return prepared
    check, error_type = await _run_check(*prepared)
    if not check.ok:
        return _result(source, check, error_type)
    state = request.app.state
    key = _key(state.settings)
    if key is None:  # unreachable: _connector_setup answered 503 already
        return problem(503, "Not configured", NOT_CONFIGURED, request.url.path)
    async with tenant_session(state.engine, context) as session:
        row_config = (
            await session.execute(
                select(ConnectorRow.config)
                .where(ConnectorRow.tenant_id == context.tenant_id, ConnectorRow.source == source)
                .with_for_update()
            )
        ).scalar_one_or_none()
        # The URL is not a secret: it lives in the connector config. A pass ends a pause.
        config = {**(row_config or {}), **({"baseUrl": base_url} if base_url else {})}
        config.pop("paused", None)
        if row_config is not None or base_url:
            stmt = insert(ConnectorRow).values(
                tenant_id=context.tenant_id, source=source, config=config
            )
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["tenant_id", "source"],
                    set_={"config": config, "updated_at": func.now()},
                )
            )
        had_access = (
            await session.execute(
                select(ConnectorCredential.source).where(
                    ConnectorCredential.tenant_id == context.tenant_id,
                    ConnectorCredential.source == source,
                )
            )
        ).first()
        old_access = None
        if had_access and source in PROVIDERS:
            try:
                old_access = await load_credentials(session, key, context.tenant_id, source)
            except CredentialError:
                old_access = None
        await save_credentials(session, key, context.tenant_id, source, credentials)
        await record_admin_change(
            session,
            context,
            "connector.access_replaced" if had_access else "connector.access_saved",
            INTERNAL_TO_API.get(source, source),
        )
    warning = None
    if old_access:
        # The new key is saved: end the old OAuth grant at the provider. A failed revoke keeps
        # the key, and the answer tells the Admin to remove the old connection (ADR-009 item 8).
        provider = PROVIDERS[source]
        revoked = await revoke_after_replace(
            provider, _oauth_client(state, source), old_access, None
        )
        warning = replace_warning(provider, revoked)
    return _result(source, check, warning=warning)


class SyncBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["backfill", "incremental", "reconcile"] = "backfill"
    startNow: bool = False  # noqa: N815


def _now() -> datetime:
    return datetime.now(UTC)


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
    """Queue a run. A backfill waits for the end of business hours (BACKFILL_QUIET_HOURS),
    unless `startNow` starts the first import of the source at once (REQ-092)."""
    source = _known_source(source)
    if body.startNow and body.kind != "backfill":
        return problem(
            422, "Invalid request", "startNow applies to a backfill only.", request.url.path
        )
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
    if await source_paused(session, source):
        return problem(409, "Source paused", PAUSED_DETAIL, request.url.path)
    if body.startNow:
        outcome = await start_backfill_now(session, tenant, source)
        if outcome in ("not_first_import", "running"):
            detail = (
                "This source already has a finished import."
                if outcome == "not_first_import"
                else "The import is already running."
            )
            return problem(409, "Import cannot start now", detail, request.url.path)
        if outcome in ("queued", "moved"):
            await record_admin_change(
                session,
                context,
                "connector.import_started_now",
                INTERNAL_TO_API.get(source, source),
            )
        queued = outcome == "queued"
    elif body.kind == "backfill":
        window = parse_quiet_hours(request.app.state.settings.backfill_quiet_hours)
        queued = await queue_backfill(session, tenant, source, _now(), window)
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


@router.get("/first-import-window")
async def first_import_window(request: Request, context: AdminContext) -> dict[str, Any]:
    """When a first import would start if queued now, so step 4 can say it before it queues."""
    now = _now()
    start = preferred_start(now, parse_quiet_hours(request.app.state.settings.backfill_quiet_hours))
    return {
        "insideBusinessHours": start is not None,
        "startsAt": (start or now).astimezone(TIMEZONE).isoformat(),
    }


class ConfirmBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runId: uuid.UUID  # noqa: N815


async def _newest_reconcile(session: AsyncSession, tenant: str, source: str) -> SyncRun | None:
    return (
        await session.execute(
            select(SyncRun)
            .where(
                SyncRun.tenant_id == tenant,
                SyncRun.source == source,
                SyncRun.job_type == "reconcile",
            )
            .order_by(SyncRun.started_at.desc(), SyncRun.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def _is_stopped(run: SyncRun | None) -> bool:
    return run is not None and run.status == "failed" and run.error == "MassDeleteStopped"


@router.get("/{source}/reconcile/stopped")
async def get_stopped_reconcile(
    source: str, request: Request, context: AdminContext, session: TenantSession
) -> Response:
    """The newest reconcile run of the source, when the mass-delete guard stopped it (AIAD-351)."""
    source = _known_source(source)
    run = await _newest_reconcile(session, context.tenant_id, source)
    if run is None or not _is_stopped(run):
        return problem(404, "Not found", "No stopped reconcile for this source.", request.url.path)
    entities = {
        entity: {"stored": values.get("stored", 0), "toDelete": values.get("toDelete", 0)}
        for entity, values in (run.counts or {}).items()
    }
    return JSONResponse(
        {"runId": str(run.id), "startedAt": run.started_at.isoformat(), "entities": entities}
    )


@router.post("/{source}/reconcile/confirm", status_code=status.HTTP_202_ACCEPTED)
async def confirm_stopped_reconcile(
    source: str,
    body: ConfirmBody,
    request: Request,
    context: AdminContext,
    session: TenantSession,
) -> Response:
    """Queue the reconcile that carries the stopped run's ID. The worker deletes, not the API."""
    source = _known_source(source)
    path = request.url.path
    tenant = context.tenant_id
    # RLS and the tenant filter hide a run of another tenant: both answer 404.
    found = (
        await session.execute(
            select(SyncRun.id).where(
                SyncRun.id == body.runId,
                SyncRun.tenant_id == tenant,
                SyncRun.source == source,
                SyncRun.job_type == "reconcile",
            )
        )
    ).first()
    if found is None:
        return problem(404, "Not found", "No such reconcile run.", path)
    newest = await _newest_reconcile(session, tenant, source)
    if newest is None or newest.id != body.runId or not _is_stopped(newest):
        return problem(
            409,
            "Not confirmable",
            "This run is not the newest stopped reconcile of the source.",
            path,
        )
    has_credentials = (
        await session.execute(
            select(ConnectorCredential.source).where(
                ConnectorCredential.tenant_id == tenant, ConnectorCredential.source == source
            )
        )
    ).first()
    if has_credentials is None:
        return problem(409, "No credentials", "Save credentials for this source first.", path)
    if await source_paused(session, source):
        return problem(409, "Source paused", PAUSED_DETAIL, path)
    kind, lane = SYNC_JOBS["reconcile"]
    queued = await enqueue(
        session,
        tenant,
        kind,
        lane,
        payload={"source": source, "confirmedRunId": str(body.runId)},
        dedupe_key=f"reconcile:{source}",
    )
    if not queued:
        return problem(
            409,
            "Already queued",
            "A reconcile for this source is already queued. Confirm again after it ends.",
            path,
        )
    await record_admin_change(
        session, context, "connector.cleanup_confirmed", INTERNAL_TO_API.get(source, source)
    )
    log.info("reconcile_confirmed", tenant_id=tenant, source=source, run_id=str(body.runId))
    return JSONResponse({"queued": True}, status_code=status.HTTP_202_ACCEPTED)


# Config keys each source accepts besides `enabled`. MOCO has none: only the aiad_owner CLI
# sets `areas` (REQ-086), and `baseUrl` belongs to the credentials endpoint.
CONFIG_KEYS: dict[str, frozenset[str]] = {
    "jira": frozenset({"projects", "sprintField", "cloudId"}),
    "notion": frozenset(
        {"projectsDatabaseId", "moreProjectsDatabaseIds", "clientsDatabaseId", "clientProperty"}
    ),
    "asana": frozenset({"workspaceGid", "projects"}),
}
_NotionId = Annotated[str, Field(max_length=64)]
_PROJECT_KEY = re.compile(r"[A-Z][A-Z0-9_]{1,9}")
_GID = re.compile(r"[0-9]{1,32}")


class ConfigBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    projects: list[str] | None = Field(None, max_length=500)
    workspaceGid: str | None = Field(None, max_length=64)  # noqa: N815
    sprintField: str | None = Field(None, pattern=r"^customfield_[0-9]{1,10}$")  # noqa: N815
    cloudId: str | None = Field(None, max_length=64)  # noqa: N815
    projectsDatabaseId: str | None = Field(None, max_length=64)  # noqa: N815
    # With projectsDatabaseId: at most 20 databases, because the access test reads each one.
    moreProjectsDatabaseIds: list[_NotionId] | None = Field(None, max_length=19)  # noqa: N815
    clientsDatabaseId: str | None = Field(None, max_length=64)  # noqa: N815
    clientProperty: str | None = Field(None, min_length=1, max_length=100)  # noqa: N815
    # The Admin confirmed the removal warning of "Change what to sync" (AIAD-383).
    confirmRemoval: bool = False  # noqa: N815


def _new_config(source: str, body: ConfigBody) -> dict[str, Any] | str:
    """The config keys to merge, or the 422 detail."""
    keys = body.model_fields_set - {"enabled", "confirmRemoval"}
    if not keys <= CONFIG_KEYS.get(source, frozenset()):
        return "A key does not belong to this source."
    values = body.model_dump(include=keys)
    if any(value is None for value in values.values()):
        return "A key cannot be null."
    projects = values.get("projects")
    if "cloudId" in values and not CLOUD_ID_RE.fullmatch(values["cloudId"]):
        return "The cloud ID is invalid."
    if source == "asana":
        # IDs only: a name never reaches the stored config.
        if "workspaceGid" in values and not _GID.fullmatch(values["workspaceGid"]):
            return "The workspace ID must be a string of digits."
        if projects is not None:
            if not projects or not all(_GID.fullmatch(gid) for gid in projects):
                return "Select at least one project. A project ID must be a string of digits."
            values["projects"] = list(dict.fromkeys(projects))
    elif projects is not None:
        if any(is_excluded(key) for key in projects):
            return "The TAL project cannot be selected."
        if not all(_PROJECT_KEY.fullmatch(key) for key in projects):
            return "A project key is invalid."
        values["projects"] = list(dict.fromkeys(projects))
    for field in ("projectsDatabaseId", "clientsDatabaseId"):
        if field in values:
            try:
                # Store the canonical form: the connector compares it.
                values[field] = normalize_page_id(values[field])
            except ValueError:
                return f"{field} must be a Notion ID (32 hex characters)."
    if "moreProjectsDatabaseIds" in values:
        try:
            more = [normalize_page_id(value) for value in values["moreProjectsDatabaseIds"]]
        except ValueError:
            return "moreProjectsDatabaseIds must be Notion IDs (32 hex characters)."
        values["moreProjectsDatabaseIds"] = list(dict.fromkeys(more))
    return values


@router.put("/{source}")
async def put_config(
    source: str, body: ConfigBody, request: Request, context: AdminContext
) -> Response:
    """Save the enable flag and the filters; changed filters queue a reconcile (REQ-010)."""
    source = _known_source(source)
    path = request.url.path
    new = _new_config(source, body)
    if isinstance(new, str):
        return problem(422, "Invalid config", new, path)
    if "cloudId" in new:
        # The address comes from the live site list of the stored access, never from the request.
        # No session dependency: this network call must hold no database connection (ADR-009
        # item 4). The session opens after it.
        listed = await _jira_site_list(request, context)
        if isinstance(listed, Response):
            return listed
        address = dict(listed[0]).get(new["cloudId"])
        if address is None:
            return problem(422, "Invalid config", "The site is not one of this access.", path)
        new = {**new, "baseUrl": address}
    async with tenant_session(request.app.state.engine, context) as session:
        return await _save_config(session, context, source, body, new, request)


def _projects_databases(config: Mapping[str, Any]) -> set[str]:
    first = config.get("projectsDatabaseId")
    return {*([first] if first else []), *(config.get("moreProjectsDatabaseIds") or [])}


async def _save_config(
    session: AsyncSession,
    context: AdminContext,
    source: str,
    body: ConfigBody,
    new: dict[str, Any],
    request: Request,
) -> Response:
    """Merge the checked keys into the stored config, in one transaction."""
    path = request.url.path
    tenant = context.tenant_id
    row = (
        await session.execute(
            select(ConnectorRow)
            .where(ConnectorRow.tenant_id == tenant, ConnectorRow.source == source)
            .with_for_update()
        )
    ).scalar_one_or_none()
    # Merge into the stored config: `areas` and `baseUrl` stay as they are.
    stored: dict[str, Any] = dict(row.config) if row else {}
    if (
        source == "asana"
        and stored.get("projects")
        and "projects" not in new
        and new.get("workspaceGid", stored.get("workspaceGid")) != stored.get("workspaceGid")
    ):
        # The stored projects belong to the old workspace: the sync must not go on reading them.
        return problem(
            422, "Invalid config", "Send the projects of the new workspace with it.", path
        )
    if "cloudId" in new and jira_site_changes(stored, new["baseUrl"]):
        # Another Jira site: the stored projects and the sprint field belong to the old one.
        if stored.get("projects") and "projects" not in new:
            return problem(
                422, "Invalid config", "Send the projects of the new site with it.", path
            )
        stored.pop("sprintField", None)
    old_first = stored.get("projectsDatabaseId")
    if source == "notion" and old_first and new.get("projectsDatabaseId", old_first) != old_first:
        # The client keys keep their database, so that the reviewed client links stay (AIAD-519).
        stored.setdefault("clientKeyDatabaseId", old_first)
    merged = {**stored, **new}
    if source in CONFIG_KEYS:
        try:
            parse_config(source, merged)
        except ValueError:
            return problem(422, "Invalid config", "The config is invalid.", path)
    changed = any(stored.get(key) != value for key, value in new.items())
    enabled = body.enabled if body.enabled is not None else (row.enabled if row else False)
    stmt = insert(ConnectorRow).values(
        tenant_id=tenant, source=source, enabled=enabled, config=merged
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["tenant_id", "source"],
            set_={"enabled": enabled, "config": merged, "updated_at": func.now()},
        )
    )
    # Only a confirmed removal of projects lets the reconcile skip the guard for them.
    deselected = (
        sorted(set(stored.get("projects") or []) - set(new.get("projects") or []))
        if source in ("jira", "asana") and body.confirmRemoval and "projects" in new
        else []
    )
    if changed:
        await record_admin_change(
            session,
            context,
            "connector.selection_changed",
            INTERNAL_TO_API.get(source, source),
            removal_confirmed=bool(deselected),
        )
    if enabled != (row.enabled if row else False):
        await record_admin_change(
            session, context, "connector.enabled_changed", INTERNAL_TO_API.get(source, source)
        )
    queued = False
    # Without credentials the job would only record a failed run (POST /sync answers 409 too).
    has_credentials = (
        await session.execute(
            select(ConnectorCredential.source).where(
                ConnectorCredential.tenant_id == tenant, ConnectorCredential.source == source
            )
        )
    ).first()
    # A paused source queues nothing (REQ-095): the filters save, the reconcile waits.
    if changed and has_credentials is not None and stored.get(PAUSED_KEY) is not True:
        kind, lane = SYNC_JOBS["reconcile"]
        queued = await enqueue(
            session,
            tenant,
            kind,
            lane,
            payload={
                "source": source,
                **({"deselectedProjects": deselected} if deselected else {}),
            },
            dedupe_key=f"reconcile:{source}",
        )
        # An incremental run stops at the last sync, so it never reads the older rows of a new
        # database. Before the first import, step 4 of the dialog queues the run (REQ-092).
        if (
            source == "notion"
            and _projects_databases(merged) - _projects_databases(stored)
            and await first_import_done(session, tenant, source)
        ):
            window = parse_quiet_hours(request.app.state.settings.backfill_quiet_hours)
            await queue_backfill(session, tenant, source, _now(), window)
    return JSONResponse({"reconcileQueued": queued})


_PAUSE = text(
    "INSERT INTO app.connector (tenant_id, source, config) VALUES (:t, :s, CAST(:c AS jsonb))"
    " ON CONFLICT (tenant_id, source)"
    " DO UPDATE SET config = app.connector.config || CAST(:c AS jsonb), updated_at = now()"
)
_RESUME = text(
    "UPDATE app.connector SET config = config - :k, updated_at = now()"
    " WHERE tenant_id = :t AND source = :s"
)


async def _has_credentials(
    session: AsyncSession, tenant: str, source: str, *, lock: bool = False
) -> bool:
    query = select(ConnectorCredential.source).where(
        ConnectorCredential.tenant_id == tenant, ConnectorCredential.source == source
    )
    if lock:
        # FOR SHARE: a remove that is still open makes this wait, and then it sees the removal.
        query = query.with_for_update(read=True)
    return (await session.execute(query)).first() is not None


async def _lock_connector(session: AsyncSession, tenant: str, source: str) -> None:
    """Lock the connector row first, as `connect_connector` does: one lock order, no deadlock.

    A source without a row (TeamOS: connect stores none) has nothing to lock. That is safe:
    a concurrent connect then touches only the credential row, so the two share one lock.
    """
    await session.execute(
        select(ConnectorRow.source)
        .where(ConnectorRow.tenant_id == tenant, ConnectorRow.source == source)
        .with_for_update()
    )


async def _set_paused(session: AsyncSession, tenant: str, source: str, paused: bool) -> None:
    # `enabled` does not change, so the widgets of the source stay visible (AIAD-335).
    if paused:
        await session.execute(_PAUSE, {"t": tenant, "s": source, "c": f'{{"{PAUSED_KEY}": true}}'})
    else:
        await session.execute(_RESUME, {"t": tenant, "s": source, "k": PAUSED_KEY})


async def _manage(
    request: Request,
    context: AdminContext,
    session: AsyncSession,
    source: str,
    action: Literal["connector.paused", "connector.resumed", "connector.access_removed"],
) -> Response:
    """Pause, resume or remove access: 409 without stored credentials. No stored record changes."""
    internal = _known_source(source)
    tenant = context.tenant_id
    no_access = problem(
        409, "No credentials", "This source has no stored access.", request.url.path
    )
    if action != "connector.paused":
        await _lock_connector(session, tenant, internal)
    if action == "connector.access_removed":
        # The row count is the existence check: of two concurrent removes only one writes audit.
        removed = await session.execute(
            delete(ConnectorCredential)
            .where(ConnectorCredential.tenant_id == tenant, ConnectorCredential.source == internal)
            .returning(ConnectorCredential.source)
        )
        if removed.first() is None:
            return no_access
    elif not await _has_credentials(session, tenant, internal, lock=action == "connector.resumed"):
        return no_access
    # Removing access also pauses: the scheduler then queues no run that could only fail.
    await _set_paused(session, tenant, internal, action != "connector.resumed")
    await record_admin_change(session, context, action, source)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{source}/pause", status_code=status.HTTP_204_NO_CONTENT)
async def pause_connector(
    source: str, request: Request, context: AdminContext, session: TenantSession
) -> Response:
    return await _manage(request, context, session, source, "connector.paused")


@router.post("/{source}/resume", status_code=status.HTTP_204_NO_CONTENT)
async def resume_connector(
    source: str, request: Request, context: AdminContext, session: TenantSession
) -> Response:
    return await _manage(request, context, session, source, "connector.resumed")


def _oauth_client(state: Any, source: str) -> OAuthClient:
    return getattr(state, "oauth_clients", {}).get(source) or OAuthClient(state.settings, source)


async def _revoke_for_removal(request: Request, context: AdminContext, source: str) -> str | None:
    """End a stored OAuth grant at the provider; the warning for the Admin, or None (AIAD-469).

    It runs before the delete, because the 401 path refreshes the stored token under the lock.
    A failure never stops the removal.
    """
    provider = PROVIDERS.get(source)
    state = request.app.state
    key = _key(state.settings)
    if provider is None or key is None:
        return None
    async with tenant_session(state.engine, context) as session:
        try:
            stored = await load_credentials(session, key, context.tenant_id, source)
        except CredentialError:
            return None
    if not stored or "refresh_token" not in stored:
        return None
    client = _oauth_client(state, source)
    result = None
    if provider.revoke_url:

        async def refresh(refused: str) -> str:
            fresh = await refresh_stored_access(
                state.engine, key, client, context.tenant_id, refused, context=context
            )
            return fresh.access_token

        result = await revoke_stored(provider, client, stored, refresh)
    return removal_warning(provider, result)


@router.delete(
    "/{source}/credentials",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={200: {"description": "Access removed; the body holds a warning"}},
)
async def remove_access(source: str, request: Request, context: AdminContext) -> Response:
    # No session dependency: the revoke calls the provider (up to three calls of 10 s), and a
    # network call must hold no database connection (ADR-009 item 4). The session opens after it.
    warning = await _revoke_for_removal(request, context, _known_source(source))
    async with tenant_session(request.app.state.engine, context) as session:
        response = await _manage(request, context, session, source, "connector.access_removed")
    if warning and response.status_code == status.HTTP_204_NO_CONTENT:
        return JSONResponse({"warning": warning})
    return response


def _access_ended(path: str, source: str = "jira") -> Response:
    return problem(409, "Access ended", ACCESS_ENDED_MESSAGES[source], path)


async def _jira_site_list(
    request: Request, context: AdminContext
) -> tuple[list[tuple[str, str]], Mapping[str, Any]] | Response:
    """The sites of the stored OAuth access and the stored config, or the problem response."""
    path = request.url.path
    prepared = await _connector_setup(request, context, "jira")
    if isinstance(prepared, Response):
        return prepared
    setup = prepared[1]
    if setup.refresh_bearer is None:
        return problem(409, "No sign-in", "Jira is not connected with a sign-in.", path)
    try:
        return await jira_sites(setup.budget, bearer=setup.refresh_bearer), setup.config
    except SourceAccessEnded:
        return _access_ended(path)
    except RateLimitedError:
        return problem(503, "Rate limited", "The source limits requests. Try later.", path)
    except Exception as exc:  # noqa: BLE001 - only the class shows, never a request detail
        log.warning("jira_sites_failed", error_type=type(exc).__name__)
        return problem(502, "Source error", "The site list could not be read.", path)


@router.get("/jira/sites")
async def list_jira_sites(request: Request, context: AdminContext) -> Response:
    """The Jira sites of the stored sign-in: cloud ID and address, no name (REQ-097).

    `selectionKept` is false for a site that is not the site of the stored project selection:
    a `PUT` for that site must send the new `projects`, so the page tells the Admin first.
    """
    listed = await _jira_site_list(request, context)
    if isinstance(listed, Response):
        return listed
    sites, config = listed
    return JSONResponse(
        [
            {
                "id": cloud_id,
                "url": url,
                "selectionKept": not (config.get("projects") and jira_site_changes(config, url)),
            }
            for cloud_id, url in sites
        ]
    )


@router.get("/jira/projects")
async def list_jira_projects(request: Request, context: AdminContext) -> Response:
    """Projects of the Jira account; TAL is listed but not selectable (REQ-010)."""
    path = request.url.path
    prepared = await _connector_setup(request, context, "jira")
    if isinstance(prepared, Response):
        return prepared
    factory, setup = prepared
    try:
        selected = set(parse_config("jira", setup.config).projects)
    except ValueError:
        return problem(409, "Invalid config", "The stored Jira config is invalid.", path)
    try:
        async with factory(setup) as connector:
            projects = await connector.list_projects()  # type: ignore[attr-defined]
    except SourceAccessEnded:
        return _access_ended(path)
    except RateLimitedError:
        return problem(503, "Rate limited", "The source limits requests. Try later.", path)
    except Exception as exc:  # noqa: BLE001 - only the class shows, never a request detail
        log.warning("jira_projects_failed", error_type=type(exc).__name__)
        return problem(502, "Source error", "The project list could not be read.", path)
    return JSONResponse(
        [
            {
                "key": key,
                "name": name,
                "selected": key in selected,
                "selectable": not is_excluded(key),
            }
            for key, name in projects
        ]
    )


async def _asana_list(
    request: Request, context: AdminContext, call: str, what: str, *args: str
) -> Response:
    """Read a live list with the stored Asana access; the list is returned, never stored."""
    path = request.url.path
    prepared = await _connector_setup(request, context, "asana")
    if isinstance(prepared, Response):
        return prepared
    factory, setup = prepared
    try:
        async with factory(setup) as connector:
            rows = await getattr(connector, call)(*args)
    except SourceAccessEnded:
        return _access_ended(path, "asana")
    except RateLimitedError:
        return problem(503, "Rate limited", "The source limits requests. Try later.", path)
    except Exception as exc:  # noqa: BLE001 - only the class shows, never a request detail
        log.warning("asana_list_failed", what=what, error_type=type(exc).__name__)
        return problem(502, "Source error", f"The {what} list could not be read.", path)
    return JSONResponse([{"id": gid, "name": name} for gid, name in rows])


@router.get("/asana/workspaces")
async def list_asana_workspaces(request: Request, context: AdminContext) -> Response:
    """The workspaces of the Asana account: ID and name (REQ-098)."""
    return await _asana_list(request, context, "list_workspaces", "workspace")


@router.get("/asana/projects")
async def list_asana_projects(
    request: Request, context: AdminContext, workspace: str = ""
) -> Response:
    """The projects of one workspace that are not archived: ID and name (REQ-098, REQ-091)."""
    if not _GID.fullmatch(workspace):  # before any request leaves the process
        return problem(
            422,
            "Invalid workspace",
            "The workspace ID must be a string of digits.",
            request.url.path,
        )
    return await _asana_list(request, context, "list_projects", "project", workspace)


@router.get("/teamos/databases")
async def list_teamos_databases(request: Request, context: AdminContext) -> Response:
    """Databases the stored access reads, by title; none under an excluded page (REQ-091)."""
    path = request.url.path
    prepared = await _connector_setup(request, context, "notion")
    if isinstance(prepared, Response):
        return prepared
    factory, setup = prepared
    try:
        async with factory(setup) as connector:
            listing = await connector.list_databases()  # type: ignore[attr-defined]
    except RateLimitedError:
        return problem(503, "Rate limited", "The source limits requests. Try later.", path)
    except Exception as exc:  # noqa: BLE001 - only the class shows, never a request detail
        log.warning("teamos_databases_failed", error_type=type(exc).__name__)
        return problem(502, "Source error", "The database list could not be read.", path)
    # The count only: a skipped database is never named in a log (REQ-057).
    log.info("teamos_databases_listed", skipped=listing.skipped)
    return JSONResponse(
        {
            "databases": [
                {"id": d.id, "title": d.title, "parentTitle": d.parent_title}
                for d in listing.databases
            ],
            "truncated": listing.truncated,
        }
    )


class ResolveLinkBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(max_length=2048)


_LINK_ID = re.compile(
    r"(?:^|-)([0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$"
)


def _notion_link_id(text: str) -> str | None:
    """The 32-hex ID in the path of a Notion link. The link is parsed, never fetched (SSRF)."""
    try:
        link = urlsplit(text.strip())
        host = link.hostname or ""
        _ = link.port
    except ValueError:
        return None
    if link.scheme != "https" or not (
        host in ("notion.so", "www.notion.so") or host.endswith(".notion.site")
    ):
        return None
    segment = link.path.rstrip("/").rsplit("/", 1)[-1].lower()
    found = _LINK_ID.search(segment)
    return found.group(1).replace("-", "") if found else None


def _link_failure(failure_class: str) -> JSONResponse:
    return JSONResponse(
        {
            "title": "Invalid link",
            "status": 422,
            "failureClass": failure_class,
            "message": LINK_FAILURES[failure_class],
        },
        status_code=422,
    )


@router.post("/teamos/resolve-link")
async def resolve_teamos_link(
    body: ResolveLinkBody, request: Request, context: AdminContext
) -> Response:
    """The database ID and title of a pasted Notion link (REQ-091)."""
    path = request.url.path
    database_id = _notion_link_id(body.url)
    if database_id is None:
        return _link_failure("not_notion_link")
    prepared = await _connector_setup(request, context, "notion")
    if isinstance(prepared, Response):
        return prepared
    factory, setup = prepared
    try:
        async with factory(setup) as connector:
            found = await connector.read_database(database_id)  # type: ignore[attr-defined]
    except RateLimitedError:
        return problem(503, "Rate limited", "The source limits requests. Try later.", path)
    except Exception as exc:  # noqa: BLE001 - only the class shows, never a request detail
        log.warning("teamos_resolve_failed", error_type=type(exc).__name__)
        return problem(502, "Source error", "The database could not be read.", path)
    if isinstance(found, str):
        return _link_failure(found)
    return JSONResponse({"id": found.id, "title": found.title})
