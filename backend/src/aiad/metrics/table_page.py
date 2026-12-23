"""SQL paging of a compiled result: sort, text filter and one page, in one statement (REQ-025).

The compiled query runs as a CTE. The request gives no SQL text: the sort column must be one of
the compiled result columns (the caller checks it) and is replaced by its position, so no
request text reaches the SQL. The CTE names its columns c0, c1, ... because the compiled SQL
does not alias every column (a dimension is `dimension_id`). The filter
is a bound `ILIKE` pattern with `%`, `_` and backslash escaped.

Order: the sort column in the database order (numbers as numbers, text by the database
collation, NULLs last in both directions), then every result column ascending. A ranked result
without a sort starts with its position column (the last hidden column) in place of a sort
column. The tie-breaker
makes the order total, so two pages never show a row twice or skip one. It can differ from
the natural order of `table_rules.py`, which the export still uses.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import TextClause, text

ROW_CAP = 1000  # a result without paging parameters returns at most this many rows
MAX_PAGE = 1000  # keeps OFFSET at 99,900 rows at most


def like_pattern(needle: str) -> str:
    """Case-insensitive "contains" pattern; backslash, `%` and `_` match themselves."""
    escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@dataclass(frozen=True)
class PageQuery:
    statement: TextClause
    params: dict[str, Any]


def build(
    sql: str,
    params: dict[str, Any],
    names: list[str],
    *,
    page: int = 1,
    page_size: int = ROW_CAP,
    sort: tuple[str, Literal["asc", "desc"]] | None = None,
    needle: str = "",
    hidden: int = 0,
    ranked: bool = False,
) -> PageQuery:
    """One row per result row: `total_rows`, the columns, then a flag that is null for the
    placeholder row of an empty page (the total still comes back).

    The last `hidden` columns come back with the row, but the table does not show them (the key
    of a row), so the text filter does not read them. `ranked`: the last column is the position
    of the row, and it leads the order when the request gives no sort."""
    ids = [f"c{n}" for n in range(len(names))]
    cols = ", ".join(ids)
    where = ""
    bound = dict(params)
    if needle.strip():
        shown = ids[: len(ids) - hidden]
        tests = [f"CAST({i} AS text) ILIKE :pg_pattern ESCAPE '\\'" for i in shown]
        where = " WHERE " + " OR ".join(tests)
        bound["pg_pattern"] = like_pattern(needle)
    order = [f"{i} ASC NULLS LAST" for i in ids]
    if sort is not None:
        column, direction = sort
        order.insert(
            0, f"{ids[names.index(column)]} {'DESC' if direction == 'desc' else 'ASC'} NULLS LAST"
        )
    elif ranked:
        order.insert(0, f"{ids[-1]} ASC NULLS LAST")
    bound["pg_limit"], bound["pg_offset"] = page_size, (page - 1) * page_size
    statement = (
        f"WITH r({cols}) AS ({sql}), f AS (SELECT {cols} FROM r{where})"  # noqa: S608
        f" SELECT t.total_rows, q.* FROM (SELECT count(*) AS total_rows FROM f) AS t"
        f" LEFT JOIN LATERAL (SELECT {cols}, true AS present FROM f"
        f" ORDER BY {', '.join(order)} LIMIT :pg_limit OFFSET :pg_offset) AS q ON true"
    )
    return PageQuery(text(statement), bound)


def split(rows: Sequence[Any]) -> tuple[int, list[list[Any]]]:
    """The total count and the result rows of a `build` statement."""
    total = int(rows[0][0])
    return total, [list(r[1:-1]) for r in rows if r[-1]]
