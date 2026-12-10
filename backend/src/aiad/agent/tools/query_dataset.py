"""Agent tool `query_dataset`: the rows of one uploaded dataset with name and upload date.

REQ-049 (ADR-006). The query comes from the widget query compiler, so the agent reads the same
rows as a dataset widget. The rows are read as `aiad_ai` inside the caller's tenant transaction,
so RLS decides which rows exist. No argument names a tenant or a user: the server fixes both when
it builds the tool. The upload date is the freshness of the answer.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.dashboards.spec import WidgetQuery
from aiad.metrics.compiler import compile_query
from aiad.uploads.datasets import Dataset, list_datasets

OpenSession = Callable[[], AbstractAsyncContextManager[AsyncSession]]

MAX_ROWS = 200
DESCRIPTION = (
    "Read the rows of one uploaded dataset (a table that a user uploaded and mapped). Call it with"
    " no dataset to list the datasets with their columns. Call it with the name or ID of a dataset"
    f" to get its rows (at most {MAX_ROWS}; `truncated` says if more exist). Name the dataset and"
    " its upload date in the answer: they are the freshness."
)


class QueryDatasetInput(BaseModel):
    dataset: str | None = Field(default=None, description="Dataset name or ID; empty lists them")
    limit: int = Field(default=50, ge=1, le=MAX_ROWS, description="Number of rows to return")


def _find(datasets: list[Dataset], wanted: str) -> Dataset | None:
    for dataset in datasets:
        if dataset.id == wanted.lower() or dataset.name.casefold() == wanted.strip().casefold():
            return dataset
    return None


async def query_dataset(
    session: AsyncSession, tenant_id: str, dataset: str | None = None, limit: int = 50
) -> dict[str, Any]:
    """List the datasets, or read one; an unknown dataset returns `{"error": ...}`."""
    datasets = await list_datasets(session, tenant_id)
    if not dataset:
        return {"datasets": [d.json() for d in datasets]}
    found = _find(datasets, dataset)
    if found is None:
        names = ", ".join(d.name for d in datasets) or "none"
        return {"error": f"Unknown dataset. Known datasets: {names}"}
    shown = max(1, min(limit, MAX_ROWS))
    compiled = compile_query(
        WidgetQuery(dataset=found.id), tenant_id, dataset_columns=found.columns
    )
    sql = f"{compiled.sql} ORDER BY row_number LIMIT :limit"
    params = {**compiled.params, "limit": shown}
    # The savepoint undoes the role switch if the query fails and the caller keeps the session.
    async with session.begin_nested():
        await session.execute(text("SET LOCAL ROLE aiad_ai"))
        rows = (await session.execute(text(sql), params)).all()
        await session.execute(text("RESET ROLE"))
    uploaded = found.uploaded_at.isoformat()
    return {
        "dataset": found.name,
        "columns": [c["name"] for c in compiled.columns],
        "rows": jsonable_encoder([list(r) for r in rows]),
        "rowCount": found.row_count,
        "truncated": found.row_count > len(rows),
        "freshness": [
            {
                "source": found.name,
                "lastSuccessAt": uploaded,
                "status": "ok",
                "message": f"Uploaded on {found.uploaded_at.date().isoformat()}.",
            }
        ],
    }


def build_query_dataset_tool(open_session: OpenSession, tenant_id: str) -> BaseTool:
    """The tool for one turn; `open_session` yields a session with the user's tenant context."""

    async def run(dataset: str | None = None, limit: int = 50) -> dict[str, Any]:
        async with open_session() as session:
            return await query_dataset(session, tenant_id, dataset, limit)

    return StructuredTool.from_function(
        coroutine=run,
        name="query_dataset",
        description=DESCRIPTION,
        args_schema=QueryDatasetInput,
    )
