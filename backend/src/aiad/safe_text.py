"""One check for a stored or returned page text section (REQ-005, REQ-030, REQ-077)."""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

MAX_SECTION_LENGTH = 2000
ELLIPSIS = "…"
MAX_CELL_LENGTH = 200
MAX_TEAM_ROWS = 100
TEAM_FIELDS = ("role", "name", "responsibilities")
_DROPPED = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})
# Anything of the form x@y: a person can paste an address into the wrong cell (REQ-077).
_EMAIL = re.compile(r"[^\s@]+@[^\s@]+")


def clean_section(value: Any, limit: int = MAX_SECTION_LENGTH) -> str | None:
    """The text with control characters removed and at most `limit` characters, else None.

    Line breaks stay (CRLF and CR become LF); a tab becomes a space. Format characters (such as
    bidi overrides) go too. Each line is trimmed and runs of blank lines shrink to one. A text
    over the limit is cut at a word boundary and ends with "…", which counts in the limit.
    The function is idempotent, so the mapping and the API both call it.
    """
    if not isinstance(value, str):
        return None
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = "".join(c for c in text if c == "\n" or unicodedata.category(c) not in _DROPPED)
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    text = text.strip()
    if not text:
        return None
    if len(text) <= limit:
        return text
    room = limit - len(ELLIPSIS)
    cut = text[:room]
    # Cut at a word boundary unless the next character already starts a new word.
    if not text[room].isspace():
        boundary = max(cut.rfind(" "), cut.rfind("\n"))
        if boundary > 0:
            cut = cut[:boundary]
    return cut.rstrip() + ELLIPSIS


def clean_cell(value: Any, limit: int = MAX_CELL_LENGTH) -> str | None:
    """One line of a table cell, at most `limit` characters; None when empty or an email address.

    Control and format characters go first, so a hidden character cannot split an address. A cell
    that holds anything like an email address is dropped whole (REQ-077). Idempotent.
    """
    if not isinstance(value, str):
        return None
    text = clean_section(value, limit=max(len(value), 1))
    if text is None:
        return None
    text = " ".join(text.split())
    if _EMAIL.search(text):
        return None
    return clean_section(text, limit)


def clean_team(value: Any) -> list[dict[str, str | None]] | None:
    """The team rows with every cell cleaned; empty rows drop; at most MAX_TEAM_ROWS; else None."""
    if not isinstance(value, Sequence) or isinstance(value, str):
        return None
    rows: list[dict[str, str | None]] = []
    for item in value:
        if not isinstance(item, Mapping):
            continue
        row = {f: clean_cell(item.get(f)) for f in TEAM_FIELDS}
        if any(row.values()):
            rows.append(row)
        if len(rows) == MAX_TEAM_ROWS:
            break
    return rows or None
