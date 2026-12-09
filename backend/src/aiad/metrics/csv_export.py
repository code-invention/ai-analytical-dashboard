"""CSV text for the table export (REQ-025). A text cell that a spreadsheet could read as a
formula gets a leading apostrophe (CSV injection)."""

import csv
import io
from typing import Any

from aiad.metrics.table_rules import js_text

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def escape_cell(value: Any) -> str:
    """Numbers stay as they are: only text can carry a formula."""
    if value is None:
        return ""
    text = js_text(value)
    if isinstance(value, str) and text.startswith(_FORMULA_START):
        return "'" + text
    return text


def to_csv(header: list[str], rows: list[list[Any]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow([escape_cell(h) for h in header])
    writer.writerows([escape_cell(c) for c in row] for row in rows)
    return out.getvalue()
