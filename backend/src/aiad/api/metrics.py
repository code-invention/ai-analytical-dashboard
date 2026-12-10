"""Metric definition endpoints (AIAD-142, REQ-020, REQ-019).

Admin or Management read. An Admin adds a draft version; a Management user approves it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from aiad.auth.guards import AdminContext, ManagementContext, require_admin_or_management
from aiad.auth.session import problem
from aiad.metrics import definitions
from aiad.metrics.compiler import METRICS
from aiad.tenancy.context import TenantContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

ReaderContext = Annotated[TenantContext, Depends(require_admin_or_management)]


class DraftBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    definitionText: str = Field(  # noqa: N815
        min_length=1, max_length=definitions.MAX_TEXT
    )


def _unknown(path: str) -> Response:
    return problem(404, "Not found", "The metric does not exist.", path)


def _supports_compare(key: str) -> bool:
    """A comparison period needs a metric with a time axis; a snapshot metric has none."""
    metric = METRICS.get(key)
    return metric is not None and not metric.snapshot


@router.get("")
async def list_metrics(context: ReaderContext, session: TenantSession) -> list[dict[str, object]]:
    versions = await definitions.list_versions(session, context.tenant_id, None)
    by_key: dict[str, list[definitions.Version]] = {}
    for version in versions:
        by_key.setdefault(version.key, []).append(version)
    return [
        {
            **definitions.summarize(key, by_key.get(key, [])),
            "supportsCompare": _supports_compare(key),
        }
        for key in definitions.METRIC_KEYS
    ]


@router.get("/{key}", response_model=None)
async def get_metric(key: str, context: ReaderContext, session: TenantSession) -> Response:
    if key not in definitions.METRIC_KEYS:
        return _unknown(f"/api/metrics/{key}")
    versions = await definitions.list_versions(session, context.tenant_id, key)
    body = {**definitions.summarize(key, versions), "versions": [v.to_json() for v in versions]}
    return JSONResponse(body)


@router.post("/{key}/versions", status_code=status.HTTP_201_CREATED, response_model=None)
async def add_version(
    key: str, body: DraftBody, context: AdminContext, session: TenantSession
) -> Response:
    path = f"/api/metrics/{key}/versions"
    if key not in definitions.METRIC_KEYS:
        return _unknown(path)
    try:
        version = await definitions.add_draft(
            session, context.tenant_id, context.user_id, key, body.definitionText
        )
    except definitions.ConflictError as error:
        return problem(409, "Conflict", str(error), path)
    return JSONResponse(version.to_json(), status_code=status.HTTP_201_CREATED)


@router.post("/{key}/versions/{version}/approve", response_model=None)
async def approve_version(
    key: str, version: int, context: ManagementContext, session: TenantSession
) -> Response:
    path = f"/api/metrics/{key}/versions/{version}/approve"
    if key not in definitions.METRIC_KEYS:
        return _unknown(path)
    try:
        approved = await definitions.approve(
            session, context.tenant_id, context.user_id, key, version
        )
    except definitions.SelfApprovalError as error:
        return problem(403, "Forbidden", str(error), path)
    except definitions.ConflictError as error:
        return problem(409, "Conflict", str(error), path)
    if approved is None:
        return problem(404, "Not found", "The version does not exist.", path)
    return JSONResponse(approved.to_json())
