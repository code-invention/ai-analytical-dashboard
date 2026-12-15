"""Uploaded datasets: list, describe and read (AIAD-198, REQ-048, REQ-049).

The data comes from `curated.v_dataset` and `curated.v_dataset_rows`, which hold the rows of
Management of the session tenant only. A replaced dataset has only the new rows, because the
confirm swaps the rows in one transaction (`core.replace_dataset`).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.auth.guards import ManagementContext
from aiad.tenancy.deps import TenantSession

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

_LIST = text(
    "SELECT dataset_id, name, uploaded_at, mapping, row_count FROM curated.v_dataset"
    " WHERE tenant_id = :tenant_id ORDER BY name"
)
_ONE = text(
    "SELECT dataset_id, name, uploaded_at, mapping, row_count FROM curated.v_dataset"
    " WHERE tenant_id = :tenant_id AND dataset_id = CAST(:id AS uuid)"
)


@dataclass(frozen=True)
class Dataset:
    id: str
    name: str
    uploaded_at: datetime
    columns: list[dict[str, str]]  # name and type of each kept column
    row_count: int

    def json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "uploadedAt": self.uploaded_at.isoformat(),
            "rowCount": self.row_count,
            "columns": self.columns,
        }


def _dataset(row: Any) -> Dataset:
    columns = [{"name": c["name"], "type": c["type"]} for c in row.mapping.get("columns", [])]
    return Dataset(str(row.dataset_id), row.name, row.uploaded_at, columns, row.row_count)


async def list_datasets(session: AsyncSession, tenant_id: str) -> list[Dataset]:
    rows = await session.execute(_LIST, {"tenant_id": tenant_id})
    return [_dataset(r) for r in rows]


async def get_dataset(session: AsyncSession, tenant_id: str, dataset_id: str) -> Dataset | None:
    try:
        dataset_id = str(UUID(dataset_id))
    except ValueError:  # the spec pattern lets some non-UUID text through
        return None
    row = (await session.execute(_ONE, {"tenant_id": tenant_id, "id": dataset_id})).first()
    return None if row is None else _dataset(row)


@router.get("", response_model=None)
async def get_datasets(context: ManagementContext, session: TenantSession) -> JSONResponse:
    found = await list_datasets(session, context.tenant_id)
    return JSONResponse([d.json() for d in found])
