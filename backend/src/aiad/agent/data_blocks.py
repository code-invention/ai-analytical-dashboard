"""Data blocks: the only form in which tool results reach the model (REQ-069, ADR-006).

The block names its source and ID, so the answer can cite it. The body is JSON with `<`
escaped, so text from a source cannot close the block or open another one.
"""

import json
from collections.abc import Mapping
from html import escape
from typing import Any


def data_block(source: str, id: str, body: Mapping[str, Any], **attrs: str | None) -> str:
    """Quote `body` as data of `source` with the given ID. Attributes with no value are left out."""
    text = json.dumps(body, ensure_ascii=False, default=str).replace("<", r"\u003c")
    pairs = {"source": source, "id": id, **{k: v for k, v in attrs.items() if v}}
    head = " ".join(f'{k}="{escape(v, quote=True)}"' for k, v in pairs.items())
    return f"<data {head}>\n{text}\n</data>"
