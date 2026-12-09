"""One check for a stored or returned page text section (REQ-005, REQ-030, REQ-077)."""

import unicodedata
from typing import Any

MAX_SECTION_LENGTH = 2000
ELLIPSIS = "…"
_DROPPED = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})


def _kept_joiner(text: str, i: int) -> bool:
    """A ZWJ or ZWNJ stays only between two non-space characters (emoji and some scripts)."""
    if text[i] not in "‌‍" or i == 0 or i + 1 >= len(text):
        return False
    return not text[i - 1].isspace() and not text[i + 1].isspace()


def clean_section(value: Any, limit: int = MAX_SECTION_LENGTH) -> str | None:
    """The text with control characters removed and at most `limit` characters, else None.

    Line breaks stay (CRLF and CR become LF); a tab becomes a space. Format characters (such as
    bidi overrides) go too, except ZWJ and ZWNJ between two non-space characters. Each line is
    trimmed (a line with two or more leading spaces keeps a two-space indent, for a list
    continuation line) and runs of blank lines shrink to one. A text over the limit
    is cut at a word boundary and ends with "…", which counts in the limit.
    The function is idempotent, so the mapping and the API both call it.
    """
    if not isinstance(value, str):
        return None
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = "".join(
        c
        for i, c in enumerate(text)
        if c == "\n" or unicodedata.category(c) not in _DROPPED or _kept_joiner(text, i)
    )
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
