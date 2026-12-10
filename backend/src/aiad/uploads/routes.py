"""POST /api/uploads: accept a CSV or XLSX file for the tenant (AIAD-196, REQ-046, REQ-069).

Management only; the tenant and the user come from the session. The column mapping routes
are in `confirm.py` (AIAD-197).
"""

import asyncio
from pathlib import Path

import anyio
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text

from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.uploads.confirm import router as confirm_router
from aiad.uploads.datasets import router as datasets_router
from aiad.uploads.sniff import RejectedFileError, sniff_file
from aiad.uploads.storage import (
    TooLargeError,
    display_name,
    new_storage_name,
    tenant_dir,
    write_limited,
)
from aiad.uploads.stream import BadMultipartError, FilePartReader, boundary_of

router = APIRouter(tags=["uploads"])
router.include_router(confirm_router)
router.include_router(datasets_router)

PATH = "/api/uploads"
# Room for the form fields and the multipart framing around the file.
BODY_OVERHEAD = 64 * 1024
_INSERT = text(
    "INSERT INTO app.upload (tenant_id, uploaded_by, file_name, kind, size_bytes, storage_name)"
    " VALUES (:tenant_id, CAST(:user_id AS uuid), :file_name, :kind, :size, :storage_name)"
    " RETURNING id, status"
)


def _too_large(limit: int) -> Response:
    mb = limit // (1024 * 1024)
    return problem(413, "File too large", f"The file is larger than the {mb} MB limit.", PATH)


def _wrong_type(reason: str) -> Response:
    return problem(415, "Unsupported file type", reason, PATH)


@router.post(PATH, status_code=201, response_model=None)
async def upload_file(request: Request, context: ManagementContext) -> Response:
    # No TenantSession here: it would hold a pooled connection in an open transaction while up
    # to 20 MB stream in. The session and role checks run in middleware and guard, without SQL.
    settings = request.app.state.settings
    limit: int = settings.upload_max_bytes
    boundary = boundary_of(request.headers.get("content-type", ""))
    if boundary is None:
        return _wrong_type("Send the file as multipart/form-data.")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit + BODY_OVERHEAD:  # early exit only
        return _too_large(limit)

    folder = tenant_dir(settings.upload_dir, context.tenant_id)
    stem = new_storage_name()
    partial = folder / f"{stem}.part"
    reader = FilePartReader(request, boundary, limit + BODY_OVERHEAD)
    try:
        try:
            size = await write_limited(reader.chunks(), partial, limit)
        except TooLargeError:
            return _too_large(limit)
        except BadMultipartError as error:
            return problem(422, "Invalid upload", str(error), PATH)
        shown = display_name(reader.client_name)
        try:
            if size == 0:
                raise RejectedFileError("The file is empty.")
            kind = await asyncio.to_thread(sniff_file, partial)
            if not shown.lower().endswith(f".{kind}"):
                raise RejectedFileError(f"The file content is {kind.upper()}; use a .{kind} name.")
        except RejectedFileError as error:
            return _wrong_type(str(error))
        final = folder / f"{stem}.{kind}"
        return await _store(request, context, partial, final, shown, kind, size)
    finally:
        # Sync on purpose: it must also run when the request task is cancelled.
        partial.unlink(missing_ok=True)


async def _store(
    request: Request,
    context: TenantContext,
    partial: Path,
    final: Path,
    shown: str,
    kind: str,
    size: int,
) -> Response:
    await anyio.Path(partial).replace(final)
    try:
        # The short transaction starts here, after the stream: replace, INSERT and COMMIT.
        async with tenant_session(request.app.state.engine, context) as session:
            row = (
                await session.execute(
                    _INSERT,
                    {
                        "tenant_id": context.tenant_id,
                        "user_id": context.user_id,
                        "file_name": shown,
                        "kind": kind,
                        "size": size,
                        "storage_name": final.name,
                    },
                )
            ).one()
    except BaseException:
        # Sync on purpose, like the .part cleanup: it must run on cancellation too.
        final.unlink(missing_ok=True)  # noqa: ASYNC240 - a failed COMMIT must leave no orphan
        raise
    body = {"id": str(row.id), "fileName": shown, "sizeBytes": size, "status": row.status}
    return JSONResponse(body, status_code=201)
