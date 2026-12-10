"""Tenant onboarding checklist (AIAD-211, REQ-085, REQ-051, REQ-066).

Four configuration items block real connections until they are done: the named contact, the
planned sources, the Entra group mapping and the review of the excluded-pages list. The data
steps (sources, first import, clients, dashboards) show progress only and block nothing.

`ensure_onboarded` is the one guard. Every route that stores a credential or enables a
connector calls it and answers 409 while the tenant is not `live`. Completing the checklist
sets `live` in the same transaction as the save. The checklist never re-opens: a later edit
that turns a done item into an open one is refused (422), so a live tenant keeps its connections.
`complete` in a response means all four configuration items are done. A tenant that migration
0056 set live has `status: live` with open items until the Admin fills them in.

A response holds the contact the Admin typed and states only: no record value (REQ-053).
"""

import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.admin.audit import record_admin_change
from aiad.admin.prebuilt_dashboards import dashboard_state
from aiad.admin.registry import review_clients
from aiad.admin.sync_overview import source_overview
from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.model.app import OnboardingChecklist
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/onboarding-checklist", tags=["admin-onboarding"])

DATA_PAGE = "/admin/data-sources"
# A plain shape check: one at-sign, a dot in the domain, no spaces. The mail service tests the rest.
_EMAIL = re.compile(r"[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+")
_ROLES = text("SELECT DISTINCT role FROM app.tenant_group_map WHERE tenant_id = :t")
_STATUS = text("SELECT status FROM app.tenant WHERE tenant_id = :t")
_COMPLETE = text("SELECT app.complete_onboarding()")

Text200 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class ChecklistBody(BaseModel):
    """Only the fields that are sent change; the others keep their stored value."""

    model_config = ConfigDict(extra="forbid")

    contactName: Text200 | None = None  # noqa: N815
    contactEmail: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)] | None
    ) = (  # noqa: N815
        None
    )
    plannedSources: (
        list[Literal["moco", "jira", "teamos", "hubspot", "claude", "github"]] | None
    ) = (  # noqa: N815
        Field(default=None, max_length=6)
    )
    excludedPagesReviewed: bool | None = None  # noqa: N815


def _stored_items(row: OnboardingChecklist | None) -> dict[str, bool]:
    """The items that the checklist row itself holds."""
    return {
        "contact": bool(row and row.contact_name and _EMAIL.fullmatch(row.contact_email)),
        "sources": bool(row and row.planned_sources),
        "excludedPages": bool(row and row.excluded_pages_reviewed),
    }


async def _load(
    session: AsyncSession, tenant: str, *, lock: bool = False
) -> OnboardingChecklist | None:
    query = select(OnboardingChecklist).where(OnboardingChecklist.tenant_id == tenant)
    if lock:
        query = query.with_for_update()
    return (await session.execute(query)).scalar_one_or_none()


async def _config_items(
    session: AsyncSession, tenant: str, row: OnboardingChecklist | None
) -> dict[str, bool]:
    roles = set((await session.execute(_ROLES, {"t": tenant})).scalars())
    stored = _stored_items(row)
    # Entra groups: both roles need a group in the map. The CLI writes the map (ADR-004).
    return {
        "contact": stored["contact"],
        "sources": stored["sources"],
        "entraGroups": {"admin", "management"} <= roles,
        "excludedPages": stored["excludedPages"],
    }


async def _data_items(session: AsyncSession, context: TenantContext) -> dict[str, bool]:
    """The same service calls as the endpoints that name them; no HTTP."""
    tenant = context.tenant_id
    overview = await source_overview(session, tenant)
    connected = [s for s, o in overview.items() if o["status"] != "not_connected"]
    imported = any(o["lastSuccessAt"] for o in overview.values())
    unlinked = False
    if imported:
        for source in ("teamos", "hubspot"):
            found = await review_clients(source, context, session)
            unlinked = unlinked or bool(found["records"])
    return {
        "connectSources": bool(connected),
        "firstImport": imported,
        "reviewClients": imported and not unlinked,
        "standardDashboards": await dashboard_state(session, tenant) == "created",
    }


def _items(kind: str, states: dict[str, bool]) -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "kind": kind,
            "state": "done" if done else "open",
            "href": DATA_PAGE if kind == "data" and not done else None,
        }
        for key, done in states.items()
    ]


async def ensure_onboarded(
    request: Request, context: TenantContext, session: AsyncSession | None = None
) -> Response | None:
    """Return the 409 problem while the tenant is not live, else None (REQ-085).

    The one guard of every route that stores a credential or enables a connector. The body
    names the open items by key only.
    """
    if session is None:
        async with tenant_session(request.app.state.engine, context) as own:
            return await ensure_onboarded(request, context, own)
    tenant = context.tenant_id
    if await session.scalar(_STATUS, {"t": tenant}) == "live":
        return None
    items = await _config_items(session, tenant, await _load(session, tenant))
    open_items = [key for key, done in items.items() if not done]
    return JSONResponse(
        status_code=409,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Onboarding incomplete",
            "status": 409,
            "detail": "Complete the onboarding checklist before you connect a source.",
            "instance": request.url.path,
            "openItems": open_items,
        },
    )


async def _view(session: AsyncSession, context: TenantContext) -> dict[str, Any]:
    tenant = context.tenant_id
    row = await _load(session, tenant)
    config = await _config_items(session, tenant, row)
    status = await session.scalar(_STATUS, {"t": tenant})
    return {
        "status": status,
        "complete": all(config.values()),
        "contactName": row.contact_name if row else "",
        "contactEmail": row.contact_email if row else "",
        "plannedSources": list(row.planned_sources) if row else [],
        "excludedPagesReviewed": bool(row and row.excluded_pages_reviewed),
        "items": _items("config", config) + _items("data", await _data_items(session, context)),
    }


@router.get("")
async def get_checklist(context: AdminContext, session: TenantSession) -> dict[str, Any]:
    return await _view(session, context)


@router.put("")
async def put_checklist(
    body: ChecklistBody, request: Request, context: AdminContext, session: TenantSession
) -> Response:
    tenant = context.tenant_id
    path = request.url.path
    row = await _load(session, tenant, lock=True)
    sent = body.model_fields_set
    if "contactEmail" in sent and body.contactEmail and not _EMAIL.fullmatch(body.contactEmail):
        return problem(422, "Invalid contact", "The contact email is not an email address.", path)
    values: dict[str, Any] = {}
    if "contactName" in sent:
        values["contact_name"] = body.contactName or ""
    if "contactEmail" in sent:
        values["contact_email"] = body.contactEmail or ""
    if "plannedSources" in sent:
        values["planned_sources"] = sorted(set(body.plannedSources or []))
    if "excludedPagesReviewed" in sent:
        values["excluded_pages_reviewed"] = bool(body.excludedPagesReviewed)
    merged = OnboardingChecklist(
        tenant_id=tenant,
        contact_name=values.get("contact_name", row.contact_name if row else ""),
        contact_email=values.get("contact_email", row.contact_email if row else ""),
        planned_sources=values.get("planned_sources", list(row.planned_sources) if row else []),
        excluded_pages_reviewed=values.get(
            "excluded_pages_reviewed", bool(row and row.excluded_pages_reviewed)
        ),
    )
    was_complete = bool(row and row.completed_at)
    before, after = _stored_items(row), _stored_items(merged)
    if was_complete and any(before[key] and not after[key] for key in before):
        return problem(
            422, "Checklist is complete", "A completed checklist keeps its done items.", path
        )
    if values:
        await session.execute(
            insert(OnboardingChecklist)
            .values(tenant_id=tenant, **values)
            .on_conflict_do_update(
                index_elements=["tenant_id"], set_={**values, "updated_at": func.now()}
            )
        )
    if not was_complete and all((await _config_items(session, tenant, merged)).values()):
        await session.execute(
            insert(OnboardingChecklist)
            .values(tenant_id=tenant, completed_at=func.now())
            .on_conflict_do_update(index_elements=["tenant_id"], set_={"completed_at": func.now()})
        )
        if await session.scalar(_COMPLETE):
            await record_admin_change(session, context, "onboarding.completed", "onboarding")
    session.expire_all()
    return JSONResponse(await _view(session, context))
