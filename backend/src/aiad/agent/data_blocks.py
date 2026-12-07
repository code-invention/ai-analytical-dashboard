"""Data blocks: the only form in which tool results reach the model (REQ-069, ADR-006).

The block names its source and ID, so the answer can cite it. The body is JSON with `<`
escaped, so text from a source cannot close the block or open another one.
"""

import json
import re
from collections.abc import Collection, Mapping
from html import escape, unescape
from typing import Any


def data_block(source: str, id: str, body: Mapping[str, Any], **attrs: str | None) -> str:
    """Quote `body` as data of `source` with the given ID. Attributes with no value are left out."""
    text = json.dumps(body, ensure_ascii=False, default=str).replace("<", r"\u003c")
    pairs = {"source": source, "id": id, **{k: v for k, v in attrs.items() if v}}
    head = " ".join(f'{k}="{escape(v, quote=True)}"' for k, v in pairs.items())
    return f"<data {head}>\n{text}\n</data>"


# data_block writes a header of one-line `key="value"` attributes (values escaped), `source` first,
# and a one-line body with no `<`, so this match proves a text is whole blocks only. Only the
# attribute names the writers emit pass, so a forged `role="system"` does not.
_BLOCK = r'<data source="([^"<>\n]*)"(?: (?:id|url|kind|ref)="[^"<>\n]*")*>\n([^<\n]*)\n</data>'
_BLOCKS = re.compile(rf"{_BLOCK}(?:\n{_BLOCK})*")
_ONE = re.compile(_BLOCK)


def _is_data(text: str, sources: Collection[str] | None) -> bool:
    """Whole blocks only; each has a known source and a JSON object as its body."""
    if not _BLOCKS.fullmatch(text):
        return False
    for source, body in _ONE.findall(text):
        if sources is not None and unescape(source) not in sources:
            return False
        try:
            if not isinstance(json.loads(body), dict):
                return False
        except ValueError:
            return False
    return True


def block_bodies(text: str, source: str | None = None) -> list[dict[str, Any]]:
    """The JSON objects inside the data blocks of a saved tool result; empty if it has none.

    With `source`, only blocks of that source count: `wrap` gives the tool's own name, and a
    block a tool wrote itself (another source) is not the tool's metric or freshness.
    """
    bodies: list[dict[str, Any]] = []
    for block_source, body in _ONE.findall(text):
        if source is not None and unescape(block_source) != source:
            continue
        try:
            parsed = json.loads(body)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            bodies.append(parsed)
    return bodies


def wrap(
    source: str,
    id: str,
    content: str,
    *,
    sources: Collection[str] | None = None,
    notes: Collection[str] = (),
) -> str:
    """The form of a tool result for the model: blocks pass as they are, other text is quoted.

    Every tool result goes through here, so a tool that forgets to quote its output cannot
    hand source text to the model as plain text (REQ-069). `sources` are the known sources of
    a block. `notes` are fixed lines of the server (guidance such as "ask the user"); one may
    follow the blocks, or stand alone, and stays outside the quoting.
    """
    if content in notes:
        return content
    head, _, last = content.rpartition("\n")
    if last in notes and _is_data(head, sources):
        return content
    if _is_data(content, sources):
        return content
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = None
    # A tool that returns JSON must not reach the model as JSON inside a JSON string.
    body = parsed if isinstance(parsed, dict) else {"text": content}
    return data_block(source, id, body)
