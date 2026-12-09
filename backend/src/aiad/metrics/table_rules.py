"""Text filter and sort of a result table, shared by the CSV export and server-side paging.

This module is the contract of the table on screen and of the exported file (REQ-025).
`DataTable.tsx` follows these rules (AIAD-436); the server owns them.

Filter: case-insensitive "contains" over the text of every cell. A null cell never matches.
Sort, one column, stable:
- Null cells come last in both directions.
- Numbers sort by value and come before text and booleans.
- Text sorts in natural order, case-insensitive: runs of digits compare as numbers
  ("x2" before "x10"), as TanStack `alphanumeric` does.
- A boolean sorts as the text "false" or "true". A column of mixed types stays in one total
  order: numbers, then text and booleans.
Rows come in JSON form (`jsonable_encoder`), as the browser receives them.
"""

import re
from typing import Any, Literal

Row = list[Any]


def js_text(value: Any) -> str:
    """JavaScript `String(value)` for text, booleans, integers and ordinary decimals.

    Exponent forms of very small or large floats can differ; no metric gives them.
    """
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


def _natural(text: str) -> list[str | int]:
    # Even positions are text, odd positions are digit runs, so two keys compare per position.
    return [int(c) if n % 2 else c for n, c in enumerate(re.split(r"(\d+)", text.lower()))]


def _key(value: Any) -> tuple[int, float, list[str | int]]:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return (1, 0.0, _natural(js_text(value)))
    return (0, float(value), [])


def sort_rows(rows: list[Row], index: int, direction: Literal["asc", "desc"]) -> list[Row]:
    """Stable sort by one column; null cells come last in both directions."""
    filled = [r for r in rows if r[index] is not None]
    empty = [r for r in rows if r[index] is None]
    return sorted(filled, key=lambda r: _key(r[index]), reverse=direction == "desc") + empty
