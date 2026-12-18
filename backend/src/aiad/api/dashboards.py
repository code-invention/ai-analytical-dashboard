"""Dashboard and widget endpoints (AIAD-178, REQ-033, REQ-026, REQ-024). Management only."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from aiad.api.ai_query import answer
from aiad.auth.guards import ManagementContext
from aiad.auth.session import problem
from aiad.dashboards import service
from aiad.dashboards.spec import WidgetSpec
from aiad.tenancy.context import tenant_session
from aiad.tenancy.deps import TenantSession

router = APIRouter(tags=["dashboards"])

Title = Annotated[str, Field(min_length=1, max_length=200)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TitleBody(_Strict):
    title: Title


class LayoutBody(_Strict):
    widgetId: UUID  # noqa: N815
    x: int = Field(ge=0, le=11)
    y: int = Field(ge=0, le=10_000)
    w: int = Field(ge=1, le=12)
    h: int = Field(ge=1, le=24)


class SharesBody(_Strict):
    userIds: list[UUID] = Field(min_length=1, max_length=50)  # noqa: N815


async def _run[T](
    path: str, action: Callable[[], Awaitable[T]], ok: Callable[[T], Response]
) -> Response:
    try:
        return ok(await action())
    except service.NotFoundError:
        return problem(404, "Not found", "The dashboard or widget does not exist.", path)
    except service.ReadOnlyError:
        return problem(403, "Forbidden", "This dashboard is shared with you view-only.", path)
    except service.InvalidInputError as error:
        return problem(422, "Unprocessable content", str(error), path)


def _json(code: int) -> Callable[[Any], Response]:
    return lambda body: JSONResponse(body, status_code=code)


def _empty(_: object) -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _who(context: ManagementContext) -> service.Caller:
    return service.Caller(context.tenant_id, context.user_id)


@router.get("/api/dashboards", response_model=None)
async def list_dashboards(context: ManagementContext, session: TenantSession) -> Response:
    body = await service.list_dashboards(session, _who(context))
    return JSONResponse(body)


@router.post("/api/dashboards", status_code=status.HTTP_201_CREATED, response_model=None)
async def create_dashboard(
    body: TitleBody, context: ManagementContext, session: TenantSession
) -> Response:
    return await _run(
        "/api/dashboards", lambda: service.create(session, _who(context), body.title), _json(201)
    )


@router.get("/api/dashboards/{dashboard_id}", response_model=None)
async def get_dashboard(
    dashboard_id: UUID, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}"
    return await _run(path, lambda: service.get(session, _who(context), dashboard_id), _json(200))


@router.put("/api/dashboards/{dashboard_id}", response_model=None)
async def rename_dashboard(
    dashboard_id: UUID, body: TitleBody, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}"
    return await _run(
        path, lambda: service.rename(session, _who(context), dashboard_id, body.title), _json(200)
    )


@router.delete("/api/dashboards/{dashboard_id}", response_model=None)
async def delete_dashboard(
    dashboard_id: UUID, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}"
    return await _run(path, lambda: service.delete(session, _who(context), dashboard_id), _empty)


@router.put("/api/dashboards/{dashboard_id}/layout", response_model=None)
async def save_layout(
    dashboard_id: UUID,
    body: Annotated[list[LayoutBody], Field(max_length=200)],
    context: ManagementContext,
    session: TenantSession,
) -> Response:
    items = [service.LayoutItem(i.widgetId, i.x, i.y, i.w, i.h) for i in body]
    path = f"/api/dashboards/{dashboard_id}/layout"
    return await _run(
        path, lambda: service.save_layout(session, _who(context), dashboard_id, items), _empty
    )


@router.post("/api/dashboards/{dashboard_id}/shares", response_model=None)
async def share_dashboard(
    dashboard_id: UUID, body: SharesBody, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}/shares"
    return await _run(
        path, lambda: service.share(session, _who(context), dashboard_id, body.userIds), _empty
    )


@router.post("/api/dashboards/{dashboard_id}/copy", status_code=201, response_model=None)
async def copy_dashboard(
    dashboard_id: UUID, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}/copy"
    return await _run(path, lambda: service.copy(session, _who(context), dashboard_id), _json(201))


@router.post("/api/dashboards/{dashboard_id}/widgets", status_code=201, response_model=None)
async def add_widget(
    dashboard_id: UUID, spec: WidgetSpec, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/dashboards/{dashboard_id}/widgets"
    return await _run(
        path, lambda: service.add_widget(session, _who(context), dashboard_id, spec), _json(201)
    )


@router.put("/api/widgets/{widget_id}", response_model=None)
async def replace_widget(
    widget_id: UUID, spec: WidgetSpec, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/widgets/{widget_id}"
    return await _run(
        path, lambda: service.replace_widget(session, _who(context), widget_id, spec), _json(200)
    )


@router.get("/api/widgets/{widget_id}/ai-query", response_model=None)
async def run_ai_query(widget_id: UUID, request: Request, context: ManagementContext) -> Response:
    """The rows of a widget on an AI query, read with the access of the caller (REQ-037).

    The SQL is the one that Apply saved with the widget. The session that reads it ends before
    the query runs.
    """
    async with tenant_session(request.app.state.engine, context) as session:
        sql = await service.widget_sql(session, widget_id)
    if sql is None:
        path = f"/api/widgets/{widget_id}/ai-query"
        return problem(404, "Not found", "The widget does not exist or has no AI query.", path)
    return await answer(request, context, sql)


@router.delete("/api/widgets/{widget_id}", response_model=None)
async def delete_widget(
    widget_id: UUID, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/widgets/{widget_id}"
    return await _run(
        path, lambda: service.delete_widget(session, _who(context), widget_id), _empty
    )
