"""Server-side check of the post-login redirect target (ADR-004, review finding PR #5)."""

import re
from urllib.parse import unquote

_MAX_DECODE_ROUNDS = 3
_DEFAULT = "/"
_ENCODED_SEPARATOR = re.compile(r"%(2f|5c)", re.IGNORECASE)


def safe_return_to(value: str | None) -> str:
    """Return `value` if it is a same-origin path, else "/".

    The value is URL-decoded until stable (max 3 rounds) and the decoded form is checked, so
    `/%252F%252Fevil.example` cannot pass. Encoded slashes and backslashes are rejected as well.
    """
    if not value or _ENCODED_SEPARATOR.search(value):
        return _DEFAULT
    decoded = value
    for _ in range(_MAX_DECODE_ROUNDS):
        step = unquote(decoded)
        if step == decoded:
            break
        decoded = step
    else:
        if unquote(decoded) != decoded:
            return _DEFAULT
    # The raw value must be a path too: `%252Fevil` decodes to `/evil` but is not one.
    if not value.startswith("/") or value.startswith("//"):
        return _DEFAULT
    if not decoded.startswith("/") or "//" in decoded.split("?", 1)[0].split("#", 1)[0]:
        return _DEFAULT  # also rejects `/.//evil`, which browsers normalise to `//evil`
    if "\\" in decoded or any(ord(c) < 0x20 or ord(c) == 0x7F for c in decoded):
        return _DEFAULT
    return value
