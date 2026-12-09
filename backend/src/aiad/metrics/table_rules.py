"""Text filter and sort of a result table, shared by the CSV export and server-side paging.

The rules match the browser table (`DataTable.tsx`): the filter is a case-insensitive
"contains" over the text of every cell as JavaScript `String(value)` shows it, and a null
cell never matches. Rows come in JSON form (`jsonable_encoder`), as the browser receives them.
"""

from typing import Any, Literal

Row = list[Any]


def js_text(value: Any) -> str:
    """The text that JavaScript `String(value)` gives for a JSON value."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def filter_rows(rows: list[Row], needle: str) -> list[Row]:
    if not needle:
        return rows
    wanted = needle.lower()
    return [r for r in rows if any(c is not None and wanted in js_text(c).lower() for c in r)]


def _key(value: Any) -> tuple[int, float, str]:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return (1, 0.0, js_text(value).lower())
    return (0, float(value), "")


def sort_rows(rows: list[Row], index: int, direction: Literal["asc", "desc"]) -> list[Row]:
    """Stable sort by one column; null cells come last in both directions."""
    filled = [r for r in rows if r[index] is not None]
    empty = [r for r in rows if r[index] is None]
    return sorted(filled, key=lambda r: _key(r[index]), reverse=direction == "desc") + empty
