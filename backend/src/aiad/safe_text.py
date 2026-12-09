"""One check for a stored or returned page text section (REQ-005, REQ-030, REQ-077)."""

import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

MAX_SECTION_LENGTH = 2000
ELLIPSIS = "…"
MAX_CELL_LENGTH = 200
MAX_TEAM_ROWS = 100
TEAM_FIELDS = ("role", "name", "responsibilities")
_JOINERS = "‌‍"
_DROPPED = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})


def _drop_joiners(text: str) -> str:
    """Keep a run of ZWJ and ZWNJ only when both outer neighbours exist and are not spaces.

    A whole run gets one answer, so a second pass finds the same neighbours and changes nothing.
    A line break counts as a space, so a run never joins characters across lines.
    """
    out: list[str] = []
    i = 0
    while i < len(text):
        if text[i] not in _JOINERS:
            out.append(text[i])
            i += 1
            continue
        end = i
        while end < len(text) and text[end] in _JOINERS:
            end += 1
        if i > 0 and end < len(text) and not text[i - 1].isspace() and not text[end].isspace():
            out.append(text[i:end])
        i = end
    return "".join(out)


def clean_section(value: Any, limit: int = MAX_SECTION_LENGTH) -> str | None:
    """The text with control characters removed and at most `limit` characters, else None.

    Line breaks stay (CRLF and CR become LF); a tab becomes a space. Format characters (such as
    bidi overrides) go too, except a run of ZWJ and ZWNJ between two non-space characters. Each
    line is trimmed (a line with two or more leading spaces keeps a two-space indent, for a list
    continuation line) and runs of blank lines shrink to one. A text over the limit
    is cut at a word boundary and ends with "…", which counts in the limit.
    The function is idempotent, so the mapping and the API both call it.
    """
    if not isinstance(value, str):
        return None
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    # Filter first, then decide each joiner run on the filtered text: a second pass changes nothing.
    text = "".join(
        c for c in text if c == "\n" or unicodedata.category(c) not in _DROPPED or c in _JOINERS
    )
    text = _drop_joiners(text)
    lines = [
        ("  " if line.startswith("  ") and line.strip() else "") + line.strip()
        for line in text.split("\n")
    ]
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
        # A cut back to a boundary must keep at least half of the room.
        if boundary > room // 2:
            cut = cut[:boundary]
    return cut.rstrip() + ELLIPSIS


def clean_cell(value: Any, limit: int = MAX_CELL_LENGTH) -> str | None:
    """One line of a table cell, at most `limit` characters; None when empty or an email address.

    Control and format characters go first, so a hidden character cannot split an address. A cell
    that holds an "@" anywhere is dropped whole (REQ-077). A mention loses its "@" before this
    check, so a typed one is never legitimate. The check runs on the NFKC form (so the full-width
    and small at signs count). It is a best-effort second control: "alex at example dot com"
    passes. The first control is that the contact column is never read. Idempotent.
    """
    if not isinstance(value, str):
        return None
    text = clean_section(value, limit=max(len(value), 1))
    if text is None:
        return None
    text = " ".join(text.split())
    if "@" in unicodedata.normalize("NFKC", text):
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
