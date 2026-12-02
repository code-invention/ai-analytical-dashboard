"""Tool run_curated_sql: model SQL as `aiad_ai`, read-only, with timeout and row cap (REQ-037).

One transaction: the user's app.* settings as `aiad_app`, then SET LOCAL ROLE aiad_ai. The
settings come first because aiad_ai has no EXECUTE on set_config (REQ-067, ADR-003).

Driver: psycopg 3. `cursor.execute(sql, prepare=True)` uses the extended protocol, which the
server rejects for several statements. Never use the simple protocol for model SQL (review
finding 3, PR #5), whatever the sqlglot check said.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg.errors
from langchain_core.tools import BaseTool, StructuredTool, ToolException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.agent.sql_guard import SqlRejectedError, check_sql
from aiad.tenancy.context import TenantContext, tenant_session

# Parameterised SET LOCAL; these run before SET ROLE, while aiad_app may call set_config.
_LIMITS = text(
    "SELECT set_config('statement_timeout', :timeout_ms, true),"
    " set_config('search_path', 'curated', true)"
)


class SqlTimeoutError(Exception):
    """The query ran longer than the timeout and the database stopped it."""


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[tuple[Any, ...]]
    truncated: bool  # more rows existed than the row cap


async def run_curated_sql(
    engine: AsyncEngine,
    context: TenantContext,
    sql: str,
    *,
    timeout_ms: int,
    row_cap: int,
    guard: Callable[[str], None] = check_sql,  # tests bypass it to prove the database defences
) -> QueryResult:
    guard(sql)
    try:
        async with tenant_session(engine, context) as session:
            await session.execute(_LIMITS, {"timeout_ms": str(timeout_ms)})
            await session.execute(text("SET TRANSACTION READ ONLY"))
            await session.execute(text("SET LOCAL ROLE aiad_ai"))
            raw = await (await session.connection()).get_raw_connection()
            async with raw.driver_connection.cursor() as cursor:  # type: ignore[union-attr]
                await cursor.execute(sql, prepare=True)
                fetched = await cursor.fetchmany(row_cap + 1)
                columns = [column.name for column in cursor.description or ()]
    except psycopg.errors.QueryCanceled as error:
        raise SqlTimeoutError(f"the query ran longer than {timeout_ms} ms") from error
    return QueryResult(columns, fetched[:row_cap], truncated=len(fetched) > row_cap)


class _Args(BaseModel):
    sql: str = Field(description="One PostgreSQL SELECT over the curated views.")


def build_run_curated_sql_tool(
    engine: AsyncEngine, context: TenantContext, *, timeout_ms: int, row_cap: int
) -> BaseTool:
    """The server fixes tenant, user and roles through `context`; the model passes only SQL."""

    async def run(sql: str) -> str:
        try:
            result = await run_curated_sql(
                engine, context, sql, timeout_ms=timeout_ms, row_cap=row_cap
            )
        except (SqlRejectedError, SqlTimeoutError) as error:
            raise ToolException(str(error)) from error
        except psycopg.Error as error:
            message = error.diag.message_primary
            raise ToolException(f"the database rejected the query: {message}") from error
        payload = {"columns": result.columns, "rows": result.rows, "truncated": result.truncated}
        return json.dumps(payload, default=str)

    return StructuredTool.from_function(
        coroutine=run,
        name="run_curated_sql",
        description=(
            "Run one read-only SELECT on the curated views. Use it only when no metric tool"
            f" answers the question. At most {row_cap} rows return; `truncated` says if more"
            " existed."
        ),
        args_schema=_Args,
        handle_tool_error=True,
    )
