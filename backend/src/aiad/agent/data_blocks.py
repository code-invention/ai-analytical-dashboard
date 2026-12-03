"""Data blocks: the only form in which tool results reach the model (REQ-069, ADR-006).

The block names its source and ID, so the answer can cite it. The body is JSON with `<`
escaped, so text from a source cannot close the block or open another one.
"""

import json
import re
from collections.abc import Mapping
from html import escape
from typing import Any


def data_block(source: str, id: str, body: Mapping[str, Any], **attrs: str | None) -> str:
    """Quote `body` as data of `source` with the given ID. Attributes with no value are left out."""
    text = json.dumps(body, ensure_ascii=False, default=str).replace("<", r"\u003c")
    pairs = {"source": source, "id": id, **{k: v for k, v in attrs.items() if v}}
    head = " ".join(f'{k}="{escape(v, quote=True)}"' for k, v in pairs.items())
    return f"<data {head}>\n{text}\n</data>"


# data_block writes a header of one-line `key="value"` attributes (values escaped) and a one-line
# body with no `<`, so this match proves a text is whole blocks only.
_BLOCK = r'<data( \w+="[^"<>\n]*")+>\n[^<\n]*\n</data>'
_BLOCKS = re.compile(rf"{_BLOCK}(\n{_BLOCK})*")


def wrap(source: str, id: str, content: str) -> str:
    """The form of a tool result for the model: blocks pass as they are, other text is quoted.

    Every tool result goes through here, so a tool that forgets to quote its output cannot
    hand source text to the model as plain text (REQ-069).
    """
    if _BLOCKS.fullmatch(content):
        return content
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = None
    # A tool that returns JSON must not reach the model as JSON inside a JSON string.
    body = parsed if isinstance(parsed, dict) else {"text": content}
    return data_block(source, id, body)
