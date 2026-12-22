"""The AI query of a widget: the checks on its SQL, and one run of it (REQ-037, REQ-043).

The SQL is model text that a user approved once. It passes the controls of the chat tool
`run_curated_sql` at the proposal, at Apply and on every run: the parser check, the check for
sensitive names, the read-only role `aiad_ai`, the timeout and a row cap. A run uses the access of
the user who looks at the widget, never the access of the user who approved it.
"""

import math
from collections.abc import Sequence
from datetime import date, time
from decimal import Decimal
from typing import Any

import psycopg
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.agent.sql_guard import SqlRejectedError, check_sql, names_sensitive_data
from aiad.agent.tools.run_curated_sql import SqlTimeoutError, run_curated_sql
from aiad.tenancy.context import TenantContext

ROW_CAP = 500  # a widget shows a chart or a short table, not an export
SENSITIVE = "the SQL names data that is not available to the AI"
KPI_SHAPE = "a kpi needs one row with one number column"
CHART_SHAPE = (
    "a line, bar or area widget needs a label column, then one number column for each series"
)
DONUT_SHAPE = "a donut needs a label column, then one number column"


def check(sql: str) -> None:
    """Raise SqlRejectedError unless `sql` may be the query of a widget."""
    check_sql(sql)
    if names_sensitive_data(sql):
        raise SqlRejectedError(SENSITIVE)


def _is_number(value: Any) -> bool:
    return value is None or (
        isinstance(value, int | float | Decimal) and not isinstance(value, bool)
    )


def shape_problem(kind: str, columns: Sequence[str], first: Sequence[Any] | None) -> str | None:
    """Why a result does not fit a widget of type `kind`, or None. `first` is its first row."""
    if not columns:
        return "the query returns no column"
    if kind == "kpi" and (len(columns) != 1 or not _is_number((first or [None])[0])):
        return KPI_SHAPE
    numbers = all(_is_number(value) for value in (first or [])[1:])
    if kind in ("line", "bar", "area") and (len(columns) < 2 or not numbers):
        return CHART_SHAPE
    # A ring shows the parts of one total: a second number column has no place in it.
    if kind == "donut" and (len(columns) != 2 or not numbers):
        return DONUT_SHAPE
    return None


async def problem(
    engine: AsyncEngine, context: TenantContext, sql: str, kind: str, *, timeout_ms: int
) -> str | None:
    """Why `sql` cannot be the query of a `kind` widget, or None. It runs the query one time,
    so the model gets the answer of the database before the user sees a broken widget."""
    try:
        result = await run_curated_sql(
            engine, context, sql, timeout_ms=timeout_ms, row_cap=1, guard=check
        )
    except (SqlRejectedError, SqlTimeoutError) as error:
        return str(error)
    except psycopg.Error as error:
        return f"the database rejected the query: {error.diag.message_primary}"
    return shape_problem(kind, result.columns, result.rows[0] if result.rows else None)


def _cell(value: Any) -> str | int | float | None:
    """A database value as the cell of a widget: a number stays a number."""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None  # JSON has no NaN and no infinity
    if value is None or isinstance(value, str | int):
        return value
    return value.isoformat() if isinstance(value, date | time) else str(value)


async def run(
    engine: AsyncEngine, context: TenantContext, sql: str, *, timeout_ms: int
) -> dict[str, Any]:
    """Run the query as `context`. The result has the columns and rows of POST /api/query."""
    result = await run_curated_sql(
        engine, context, sql, timeout_ms=timeout_ms, row_cap=ROW_CAP, guard=check
    )
    return {
        "columns": [{"name": name} for name in result.columns],
        "rows": [[_cell(value) for value in row] for row in result.rows],
        "truncated": result.truncated,
    }
