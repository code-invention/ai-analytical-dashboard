"""The routes that propose and confirm the column mapping (AIAD-197, REQ-047, REQ-077).

No pooled connection and no transaction stays open while the model runs or while the sample is
read. The confirm loads the rows in one transaction, with the file read in batches. Order of a
confirm: COMMIT the rows and the status, then delete the file, then mark `file_deleted_at`.
A crash after the COMMIT keeps the data and leaves the file; the cleanup job removes it later.
"""

import asyncio
import json
import time
import uuid
from decimal import Decimal
from itertools import islice
from typing import Any

import structlog
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.agent.guard import CapReachedError
from aiad.ai_provider import build_provider
from aiad.audit.writer import AuditEvent, AuditWriter
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.uploads import mapping as m
from aiad.uploads.storage import stored_path

_NO_AI_NOTE = "The AI proposal is not available: names come from the header and every type is text."
_CAP_NOTE = (
    "The monthly AI limit of your organisation is reached, so there is no AI proposal:"
    " names come from the header and every type is text. You can still map the columns by hand."
)

router = APIRouter(tags=["uploads"])
log = structlog.get_logger()

_GET = text(
    "SELECT id, file_name, kind, storage_name, status, mapping, file_deleted_at"
    " FROM app.upload WHERE id = CAST(:id AS uuid)"
)
_LOCK = text(
    "UPDATE app.upload SET status = 'loaded', mapping = CAST(:mapping AS jsonb),"
    " dataset_id = CAST(:dataset AS uuid)"
    " WHERE id = CAST(:id AS uuid) AND status = 'received' AND file_deleted_at IS NULL"
    " RETURNING id"
)
_DATASET = text(
    "SELECT core.create_upload_dataset(CAST(:id AS uuid), :name, CAST(:mapping AS jsonb))"
)
_REPLACE = text("SELECT core.replace_dataset(CAST(:id AS uuid), CAST(:mapping AS jsonb))")
_ROWS = text("SELECT core.load_dataset_rows(CAST(:dataset AS uuid), :start, CAST(:rows AS jsonb))")
_MARK = text("UPDATE app.upload SET file_deleted_at = now() WHERE id = CAST(:id AS uuid)")


_NOT_FOUND = "P0002"  # raised by core.replace_dataset


class _Conflict(Exception):
    """The upload is not open for a mapping any more."""


def _path(upload_id: str) -> str:
    return f"/api/uploads/{upload_id}"


def _gone(instance: str) -> Response:
    return problem(
        409, "Upload not open", "The upload has a mapping or its file is gone.", instance
    )


async def _read(request: Request, context: TenantContext, upload_id: uuid.UUID) -> Any:
    async with tenant_session(request.app.state.engine, context) as session:
        return (await session.execute(_GET, {"id": str(upload_id)})).first()


def _provider(request: Request) -> Any:
    """The small-model provider; None when the AI is not configured (the default mapping runs)."""
    state = request.app.state
    if not hasattr(state, "upload_provider"):
        settings = state.settings
        state.upload_provider = None
        if settings.ai_provider and settings.ai_small_model:
            small = settings.model_copy(update={"ai_chat_model": settings.ai_small_model})
            state.upload_provider = build_provider(small)
    return state.upload_provider


@router.get("/api/uploads/{upload_id}/mapping-proposal", response_model=None)
async def mapping_proposal(
    upload_id: uuid.UUID, request: Request, context: ManagementContext
) -> Response:
    instance = _path(str(upload_id)) + "/mapping-proposal"
    row = await _read(request, context, upload_id)
    if row is None:
        return problem(404, "Upload not found", "No such upload.", instance)
    if row.status == "loaded":  # confirmed: return the saved mapping, no model call
        body = {"uploadId": str(upload_id), "status": "loaded", "columns": row.mapping}
        return JSONResponse(body)
    if row.file_deleted_at is not None:
        return _gone(instance)
    settings = request.app.state.settings
    path = stored_path(settings.upload_dir, context.tenant_id, row.storage_name)
    try:
        sample = await asyncio.to_thread(m.read_sample, path, row.kind)
    except (m.UnreadableFileError, FileNotFoundError) as error:
        if isinstance(error, FileNotFoundError):
            return _gone(instance)
        return problem(422, "Unreadable file", str(error), instance)
    provider = _provider(request)
    capped = False
    if provider is not None:
        try:  # before the model call; the check holds no connection afterwards
            await request.app.state.cap_guard.ensure_under_cap(context)
        except CapReachedError:
            capped, provider = True, None
    started = time.monotonic()
    columns, source, usage, failed = await m.propose(provider, str(upload_id), sample)
    flagged = m.flagged_columns(sample)
    if usage is not None or failed:
        await AuditWriter(request.app.state.engine).write(
            AuditEvent(
                tenant_id=context.tenant_id,
                user_id=context.user_id,
                step_type="model_call",
                status="failed" if failed else "ok",
                tool_name="upload_mapping",
                input_summary="column mapping proposal",
                tokens_in=usage.input_tokens if usage else 0,
                tokens_out=usage.output_tokens if usage else 0,
                cost_usd=usage.cost_usd if usage else Decimal(0),
                duration_ms=int((time.monotonic() - started) * 1000),
            )
        )
    body = {
        "uploadId": str(upload_id),
        "status": row.status,
        "source": source,
        "note": None if source == "model" else _CAP_NOTE if capped else _NO_AI_NOTE,
        "columns": [
            {
                "index": i,
                "header": header,
                "name": name,
                "type": kind,
                "neverStore": flagged[i],
                "warning": m.WARNING if flagged[i] else None,
            }
            for i, (header, (name, kind)) in enumerate(zip(sample.header, columns, strict=True))
        ],
    }
    return JSONResponse(body)


async def _load(
    session: AsyncSession,
    context: TenantContext,
    row: Any,
    body: m.ConfirmBody,
    path: Any,
    dataset_id: str,
) -> int:
    saved = m.stored_mapping(body)
    claimed = await session.execute(
        _LOCK, {"id": str(row.id), "mapping": json.dumps(saved), "dataset": dataset_id}
    )
    if claimed.first() is None:
        raise _Conflict
    # A dropped column never contributes a name, a type or a value, whatever else it carries.
    keep = [
        (c.index, c.name, c.type)
        for c in sorted(body.columns, key=lambda c: c.index)
        if not c.drop and c.name is not None and c.type is not None
    ]
    name = f"{row.file_name.rsplit('.', 1)[0][:80]} ({str(row.id)[:8]})"
    columns = [{"name": n, "type": t} for _, n, t in keep]
    stored = json.dumps({"columns": columns})
    if body.replaceDatasetId is None:
        await session.execute(_DATASET, {"id": dataset_id, "name": name, "mapping": stored})
    else:  # the old rows go in this transaction; a failed load keeps them
        await session.execute(_REPLACE, {"id": dataset_id, "mapping": stored})
    rows = m.iter_rows(path, row.kind, keep)
    total = 0
    try:
        while batch := await asyncio.to_thread(lambda: list(islice(rows, m.BATCH))):
            payload = json.dumps(batch, ensure_ascii=False)
            await session.execute(_ROWS, {"dataset": dataset_id, "start": total, "rows": payload})
            total += len(batch)
    finally:
        await asyncio.to_thread(rows.close)
    return total


@router.put("/api/uploads/{upload_id}/mapping", response_model=None)
async def confirm_mapping(
    upload_id: uuid.UUID, body: m.ConfirmBody, request: Request, context: ManagementContext
) -> Response:
    instance = _path(str(upload_id)) + "/mapping"
    row = await _read(request, context, upload_id)
    if row is None:
        return problem(404, "Upload not found", "No such upload.", instance)
    if row.status != "received" or row.file_deleted_at is not None:
        return _gone(instance)
    path = stored_path(request.app.state.settings.upload_dir, context.tenant_id, row.storage_name)
    try:
        sample = await asyncio.to_thread(m.read_sample, path, row.kind)
        header = sample.header
    except (m.UnreadableFileError, FileNotFoundError) as error:
        if isinstance(error, FileNotFoundError):
            return _gone(instance)
        return problem(422, "Unreadable file", str(error), instance)
    if (message := m.check_confirm(body, len(header))) is not None:
        return problem(422, "Invalid mapping", message, instance)
    flagged = m.flagged_columns(sample)
    dataset_id = str(body.replaceDatasetId or uuid.uuid4())
    try:
        async with tenant_session(request.app.state.engine, context) as session:
            total = await _load(session, context, row, body, path, dataset_id)
    except (_Conflict, FileNotFoundError):  # the claim rolled back with the transaction
        return _gone(instance)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) != _NOT_FOUND:
            raise
        return problem(404, "Dataset not found", "No such dataset to replace.", instance)
    except m.UnreadableFileError as error:
        return problem(422, "Unreadable file", str(error), instance)
    deleted = await _delete_file(request, context, row.id, path)
    return JSONResponse(
        {
            "uploadId": str(upload_id),
            "status": "loaded",
            "datasetId": dataset_id,
            "rows": total,
            "fileDeleted": deleted,
            "columns": m.stored_mapping(body),
            "warnings": [
                {"index": c.index, "warning": m.WARNING}
                for c in body.columns
                if not c.drop and flagged[c.index]
            ],
        }
    )


async def _delete_file(request: Request, context: TenantContext, upload_id: Any, path: Any) -> bool:
    """Delete the original after the COMMIT; a failed delete keeps the data; the cleanup retries."""
    try:
        await asyncio.to_thread(path.unlink, missing_ok=True)
        async with tenant_session(request.app.state.engine, context) as session:
            await session.execute(_MARK, {"id": str(upload_id)})
    except Exception as error:  # noqa: BLE001 - the data is committed; never fail the confirm
        log.warning("upload_file_delete_failed", error_type=type(error).__name__)
        return False
    return True
