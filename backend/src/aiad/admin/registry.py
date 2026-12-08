"""AIAD registry clients and projects for the Admin mapping screen (AIAD-291, REQ-017).

No source is the master system, so an Admin creates the registry records, by name or from one
unlinked source record. All routes call database functions, because aiad_app has no grant on
the core tables (migration 0030). Only records with source 'aiad' can change.
"""

import uuid
from collections.abc import Sequence
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from aiad.admin.lookalike import normalise
from aiad.admin.sync_overview import API_TO_INTERNAL
from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.model.link_suggestions import KIND as LINK_SUGGEST
from aiad.sync.queue import enqueue
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/admin/registry", tags=["admin-mapping"])

EntityType = Literal["clients", "projects"]
_SINGULAR = {"clients": "client", "projects": "project"}
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

_LIST = text("SELECT * FROM core.admin_list_registry(:t)")
_UNLINKED = text("SELECT * FROM core.admin_list_unlinked_records(:t)")
_CREATE = text("SELECT * FROM core.admin_create_registry_record(:t, :name, :source, :sid, :client)")
_LINK = text("SELECT core.admin_link_registry_record(:t, :id, :source, :sid)")
_UPDATE = text("SELECT core.admin_update_registry_record(:t, :id, :name, :set_client, :client)")
_DELETE = text("SELECT core.admin_delete_registry_record(:t, :id)")
ReviewSource = Literal["teamos", "hubspot"]


class FromSourceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: ReviewSource
    sourceIds: list[Annotated[str, StringConstraints(min_length=1, max_length=200)]] = Field(  # noqa: N815
        min_length=1, max_length=500
    )


class LinkBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=40)
    sourceId: str = Field(min_length=1, max_length=200)  # noqa: N815


class CreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    source: str | None = Field(default=None, min_length=1, max_length=40)
    sourceId: str | None = Field(default=None, min_length=1, max_length=200)  # noqa: N815
    clientId: uuid.UUID | None = None  # noqa: N815

    @model_validator(mode="after")
    def _by_name_or_source(self) -> "CreateBody":
        if self.name is not None and (self.source or self.sourceId):
            raise ValueError("send a name or a source record, not both")
        if self.name is None and not (self.source and self.sourceId):
            raise ValueError("send a name, or the source and sourceId of a source record")
        return self


class UpdateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    clientId: uuid.UUID | None = None  # noqa: N815

    @model_validator(mode="after")
    def _something_to_change(self) -> "UpdateBody":
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        if not self.model_fields_set:
            raise ValueError("send a name or a clientId")
        return self


def _no_client(entity_type: str, path: str, client_id: object) -> Response | None:
    if client_id is not None and entity_type == "clients":
        return problem(422, "Invalid client", "A client has no client.", path)
    return None


def _problem_for(code: int, path: str) -> Response:
    if code == -1:
        return problem(404, "Not found", "The record does not exist.", path)
    if code == -2:
        return problem(409, "Already linked", "The source record is linked already.", path)
    if code == -3:
        return problem(409, "Name taken", "A registry record has this name already.", path)
    if code == -4:
        return problem(422, "Invalid client", "The client is not an AIAD registry client.", path)
    if code == -6:
        return problem(404, "Source record not found", "The source record does not exist.", path)
    return problem(422, "Invalid name", "The name is empty.", path)


def _records(rows: Sequence[Any], entity_type: str) -> list[dict[str, object]]:
    records: dict[uuid.UUID, dict[str, object]] = {}
    links: dict[uuid.UUID, list[dict[str, str]]] = {}
    for r in rows:
        if r.out_id not in records:
            records[r.out_id] = {"id": str(r.out_id), "name": r.out_name}
            if entity_type == "projects":
                records[r.out_id]["clientId"] = str(r.out_client_id) if r.out_client_id else None
            links[r.out_id] = []
            records[r.out_id]["links"] = links[r.out_id]
        if r.out_source is not None:
            links[r.out_id].append(
                {"source": r.out_source, "sourceId": r.out_source_id, "name": r.out_source_name}
            )
    return list(records.values())


@router.get("/{entity_type}")
async def list_registry(
    entity_type: EntityType, _: AdminContext, session: TenantSession
) -> list[dict[str, object]]:
    rows = (await session.execute(_LIST, {"t": _SINGULAR[entity_type]})).all()
    return _records(rows, entity_type)


@router.get("/{entity_type}/unlinked-records")
async def list_unlinked(
    entity_type: EntityType, _: AdminContext, session: TenantSession
) -> list[dict[str, str]]:
    rows = (await session.execute(_UNLINKED, {"t": _SINGULAR[entity_type]})).all()
    return [{"source": r.out_source, "sourceId": r.out_source_id, "name": r.out_name} for r in rows]


@router.get("/clients/review")
async def review_clients(
    source: ReviewSource, _: AdminContext, session: TenantSession
) -> dict[str, list[dict[str, object]]]:
    internal = API_TO_INTERNAL.get(source, source)
    unlinked = (await session.execute(_UNLINKED, {"t": "client"})).all()
    existing = {
        normalise(r.out_name): r.out_name
        for r in (await session.execute(_LIST, {"t": "client"})).all()
        if r.out_name
    }
    rows = sorted(
        ((r.out_name, r.out_source_id) for r in unlinked if r.out_source == internal),
        key=lambda r: (r[0].casefold(), r[1]),
    )
    first: dict[str, str] = {}
    records: list[dict[str, object]] = []
    for name, source_id in rows:
        key = normalise(name)
        hint: dict[str, str] | None = None
        selected = False
        if key in existing:
            hint = {"kind": "existing_client", "clientName": existing[key]}
        elif key in first:
            hint = {"kind": "lookalike", "name": first[key]}
        else:
            first[key] = name
            selected = True
        records.append(
            {"sourceId": source_id, "name": name, "group": key, "selected": selected, "hint": hint}
        )
    return {"records": records}


@router.post("/clients/from-source")
async def create_clients_from_source(
    body: FromSourceBody, context: AdminContext, session: TenantSession
) -> dict[str, int]:
    created = 0
    internal = API_TO_INTERNAL.get(body.source, body.source)
    # Sorted and unique: two Admins with overlapping IDs lock (tenant_id, lower(name)) in one order.
    for source_id in sorted(set(body.sourceIds)):
        params = {"t": "client", "name": None, "source": internal, "sid": source_id, "client": None}
        try:
            # One savepoint per record, so a database error undoes only that record.
            async with session.begin_nested():
                row = (await session.execute(_CREATE, params)).one()
        except DBAPIError:
            continue
        # Linked by another Admin, gone, or name taken: the others still go on.
        if row.out_code == 0:
            created += 1
    if created:
        await enqueue(
            session,
            context.tenant_id,
            LINK_SUGGEST,
            "low",
            dedupe_key=f"{LINK_SUGGEST}:{context.tenant_id}",
        )
    return {"created": created, "unchanged": len(body.sourceIds) - created}


@router.post("/{entity_type}", status_code=201, response_model=None)
async def create(
    entity_type: EntityType, body: CreateBody, context: AdminContext, session: TenantSession
) -> Response:
    path = f"/api/admin/registry/{entity_type}"
    if (bad := _no_client(entity_type, path, body.clientId)) is not None:
        return bad
    row = (
        await session.execute(
            _CREATE,
            {
                "t": _SINGULAR[entity_type],
                "name": body.name,
                "source": body.source,
                "sid": body.sourceId,
                "client": body.clientId,
            },
        )
    ).one()
    if row.out_code != 0:
        return _problem_for(row.out_code, path)
    # New records are matched against the unlinked source records without waiting for a sync.
    await enqueue(
        session,
        context.tenant_id,
        LINK_SUGGEST,
        "low",
        dedupe_key=f"{LINK_SUGGEST}:{context.tenant_id}",
    )
    links = (
        [{"source": body.source, "sourceId": body.sourceId, "name": row.out_source_name}]
        if body.source
        else []
    )
    record: dict[str, object] = {"id": str(row.out_id), "name": row.out_name, "links": links}
    if entity_type == "projects":
        record["clientId"] = str(body.clientId) if body.clientId else None
    return JSONResponse(record, status_code=201)


@router.post("/{entity_type}/{record_id}/links", status_code=201, response_model=None)
async def link_record(
    entity_type: EntityType,
    record_id: uuid.UUID,
    body: LinkBody,
    context: AdminContext,
    session: TenantSession,
) -> Response:
    path = f"/api/admin/registry/{entity_type}/{record_id}/links"
    internal = API_TO_INTERNAL.get(body.source, body.source)
    params = {
        "t": _SINGULAR[entity_type],
        "id": record_id,
        "source": internal,
        "sid": body.sourceId,
    }
    code = (await session.execute(_LINK, params)).scalar_one()
    if code != 0:
        return _problem_for(code, path)
    await enqueue(
        session,
        context.tenant_id,
        LINK_SUGGEST,
        "low",
        dedupe_key=f"{LINK_SUGGEST}:{context.tenant_id}",
    )
    rows = (await session.execute(_LIST, {"t": _SINGULAR[entity_type]})).all()
    record = next(r for r in _records(rows, entity_type) if r["id"] == str(record_id))
    return JSONResponse(record, status_code=201)


@router.patch("/{entity_type}/{record_id}", response_model=None)
async def update(
    entity_type: EntityType,
    record_id: uuid.UUID,
    body: UpdateBody,
    _: AdminContext,
    session: TenantSession,
) -> Response:
    path = f"/api/admin/registry/{entity_type}/{record_id}"
    if (
        bad := _no_client(entity_type, path, "clientId" in body.model_fields_set or None)
    ) is not None:
        return bad
    code = (
        await session.execute(
            _UPDATE,
            {
                "t": _SINGULAR[entity_type],
                "id": record_id,
                "name": body.name,
                "set_client": "clientId" in body.model_fields_set,
                "client": body.clientId,
            },
        )
    ).scalar_one()
    if code != 0:
        return _problem_for(code, path)
    return Response(status_code=204)


@router.delete("/{entity_type}/{record_id}", status_code=204, response_model=None)
async def delete(
    entity_type: EntityType, record_id: uuid.UUID, _: AdminContext, session: TenantSession
) -> Response:
    path = f"/api/admin/registry/{entity_type}/{record_id}"
    code = (
        await session.execute(_DELETE, {"t": _SINGULAR[entity_type], "id": record_id})
    ).scalar_one()
    if code != 0:
        return _problem_for(code, path)
    return Response(status_code=204)
