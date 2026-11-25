"""TeamOS excluded-pages API and import (AIAD-135, REQ-057, REQ-005).

An excluded page is skipped by the TeamOS connector and the index. Adding a page queues a
reconcile job, which removes the data already stored for it (REQ-009). The job uses the same
dedupe key as the nightly schedule, so one open reconcile job per tenant covers every add.
"""

import re
from collections.abc import Iterable

import structlog
from fastapi import APIRouter, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.auth.guards import AdminContext
from aiad.auth.session import problem
from aiad.sync.queue import enqueue
from aiad.sync.scheduler import RECONCILE
from aiad.tenancy.deps import TenantSession

log = structlog.get_logger()
SOURCE = "notion"  # the TeamOS connector's internal source name
MAX_TITLE = 300
_PAGE_ID = re.compile(r"[0-9a-f]{32}")

router = APIRouter(prefix="/api/admin/teamos/excluded-pages", tags=["admin-connectors"])

_LIST = text("SELECT page_id, title, added_at FROM app.excluded_page ORDER BY added_at, page_id")
_INSERT = text(
    "INSERT INTO app.excluded_page (tenant_id, page_id, title)"
    " VALUES (:tenant_id, :page_id, :title) ON CONFLICT DO NOTHING"
)
_DELETE = text("DELETE FROM app.excluded_page WHERE tenant_id = :tenant_id AND page_id = :page_id")


def normalize_page_id(value: str) -> str:
    """Return the canonical page ID (32 lower-case hex, no dashes); the connector compares this."""
    page_id = value.strip().lower().replace("-", "")
    if not _PAGE_ID.fullmatch(page_id):
        raise ValueError("page ID must be a Notion page ID (32 hex characters)")
    return page_id


class ExcludePageBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pageId: str = Field(min_length=1, max_length=64)  # noqa: N815
    title: str | None = Field(None, min_length=1, max_length=MAX_TITLE)


async def add_pages(
    session: AsyncSession, tenant_id: str, pages: Iterable[tuple[str, str | None]]
) -> int:
    """Insert the pages (IDs already normalised); queue one reconcile job if any is new."""
    added = 0
    for page_id, title in pages:
        result = await session.execute(
            _INSERT, {"tenant_id": tenant_id, "page_id": page_id, "title": title}
        )
        added += result.rowcount  # type: ignore[attr-defined]
    if added:
        queued = await enqueue(
            session,
            tenant_id,
            RECONCILE,
            "high",
            payload={"source": SOURCE},
            dedupe_key=f"reconcile:{SOURCE}",
        )
        if not queued:
            log.info("reconcile_already_queued", tenant_id=tenant_id, source=SOURCE)
    return added


def parse_import(lines: Iterable[str]) -> list[tuple[str, str | None]]:
    """Read `<pageId> [title]` per line; blank lines and `#` comments are skipped."""
    pages: list[tuple[str, str | None]] = []
    for number, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        page, _, title = line.partition(" ")
        title = title.strip()
        if len(title) > MAX_TITLE:
            raise ValueError(f"line {number}: title longer than {MAX_TITLE} characters")
        try:
            pages.append((normalize_page_id(page), title or None))
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from None
    return pages


@router.get("")
async def list_excluded_pages(_: AdminContext, session: TenantSession) -> list[dict[str, object]]:
    rows = (await session.execute(_LIST)).all()
    return [{"pageId": r.page_id, "title": r.title, "addedAt": r.added_at} for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=None)
async def exclude_page(
    body: ExcludePageBody, context: AdminContext, session: TenantSession
) -> Response:
    try:
        page_id = normalize_page_id(body.pageId)
    except ValueError as error:
        return problem(422, "Invalid page ID", str(error), "/api/admin/teamos/excluded-pages")
    added = await add_pages(session, context.tenant_id, [(page_id, body.title)])
    if not added:
        return JSONResponse({"pageId": page_id}, status_code=status.HTTP_200_OK)
    return JSONResponse({"pageId": page_id}, status_code=status.HTTP_201_CREATED)


@router.delete("/{pageId}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def remove_excluded_page(
    pageId: str,
    context: AdminContext,
    session: TenantSession,  # noqa: N803
) -> Response:
    path = f"/api/admin/teamos/excluded-pages/{pageId}"
    try:
        normalized = normalize_page_id(pageId)
    except ValueError as error:
        return problem(422, "Invalid page ID", str(error), path)
    result = await session.execute(_DELETE, {"tenant_id": context.tenant_id, "page_id": normalized})
    if not result.rowcount:  # type: ignore[attr-defined]
        return problem(404, "Not found", "The page is not on the list.", path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
