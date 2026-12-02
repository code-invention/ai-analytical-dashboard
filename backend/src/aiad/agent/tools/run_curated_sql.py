"""Tool run_curated_sql: model SQL as `aiad_ai`, read-only, with timeout and row cap (REQ-037).

One transaction: the user's app.* settings as `aiad_app`, then SET LOCAL ROLE aiad_ai. The
settings come first because aiad_ai has no EXECUTE on set_config (REQ-067, ADR-003).

Driver: psycopg 3. `cursor.stream(sql)` uses the extended protocol, which the server rejects
for several statements, and reads one row at a time, so the row cap and the byte cap bound the
memory of the API. Never use the simple protocol for model SQL (review finding 3, PR #5),
whatever the sqlglot check said.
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

# Stop reading when the rows hold this many characters (a few huge values must not fill memory).
MAX_RESULT_BYTES = 2_000_000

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
    truncated: bool  # more rows existed than the row cap, or the byte cap stopped the read


async def run_curated_sql(
    engine: AsyncEngine,
    context: TenantContext,
    sql: str,
    *,
    timeout_ms: int,
    row_cap: int,
    max_bytes: int = MAX_RESULT_BYTES,
    guard: Callable[[str], None] = check_sql,  # tests bypass it to prove the database defences
) -> QueryResult:
    guard(sql)
    try:
        async with tenant_session(engine, context) as session:
            await session.execute(_LIMITS, {"timeout_ms": str(timeout_ms)})
            await session.execute(text("SET TRANSACTION READ ONLY"))
            await session.execute(text("SET LOCAL ROLE aiad_ai"))
            raw = await (await session.connection()).get_raw_connection()
            driver: psycopg.AsyncConnection[Any] = raw.driver_connection  # type: ignore[assignment]
            async with driver.cursor() as cursor:
                fetched: list[tuple[Any, ...]] = []
                size = 0
                over_bytes = stopped = False
                stream = cursor.stream(sql)
                try:
                    async for row in stream:
                        fetched.append(row)
                        size += sum(len(str(value)) for value in row)
                        over_bytes = size > max_bytes
                        if len(fetched) > row_cap or over_bytes:
                            # Closing the stream would wait for the rest of the result.
                            await driver.cancel_safe()
                            stopped = True
                            break
                finally:
                    try:
                        await stream.aclose()  # type: ignore[attr-defined]
                    except psycopg.errors.QueryCanceled:
                        if not stopped:
                            raise
                columns = [column.name for column in cursor.description or ()]
    except psycopg.errors.QueryCanceled as error:
        raise SqlTimeoutError(f"the query ran longer than {timeout_ms} ms") from error
    if over_bytes:
        fetched.pop()  # the row that crossed the byte cap is not returned
    return QueryResult(columns, fetched[:row_cap], truncated=over_bytes or len(fetched) > row_cap)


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
