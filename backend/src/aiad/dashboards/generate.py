"""Generate the widget spec JSON Schema and TypeScript types from `WidgetSpec`.

Run from `backend/`: `uv run python -m aiad.dashboards.generate` (or `npm run generate:spec`
in `frontend/`). A test fails when the committed files differ from this output.
"""

import json
from pathlib import Path
from typing import Any

from aiad.dashboards.spec import WidgetSpec

REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO_ROOT / "docs" / "api" / "widget-spec.schema.json"
TYPES_PATH = REPO_ROOT / "frontend" / "src" / "generated" / "widget-spec.ts"

_HEADER = "// Generated from backend/src/aiad/dashboards/spec.py. Do not edit.\n"


def _close_pattern_objects(node: Any) -> Any:
    """Pydantic omits additionalProperties:false next to patternProperties; keys must match."""
    if isinstance(node, dict):
        out = {k: _close_pattern_objects(v) for k, v in node.items()}
        if "patternProperties" in out and "additionalProperties" not in out:
            out["additionalProperties"] = False
        return out
    if isinstance(node, list):
        return [_close_pattern_objects(v) for v in node]
    return node


def render_schema() -> str:
    schema = _close_pattern_objects(WidgetSpec.model_json_schema())
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def _ts(node: dict[str, Any]) -> str:
    if "$ref" in node:
        return str(node["$ref"]).rsplit("/", 1)[-1]
    if "const" in node:
        return json.dumps(node["const"])
    if "enum" in node:
        return " | ".join(json.dumps(v) for v in node["enum"])
    if "anyOf" in node:
        return " | ".join(dict.fromkeys(_ts(n) for n in node["anyOf"]))
    kind = node.get("type")
    if kind == "string":
        return "string"
    if kind in ("integer", "number"):
        return "number"
    if kind == "boolean":
        return "boolean"
    if kind == "null":
        return "null"
    if kind == "array":
        item = _ts(node["items"])
        return f"({item})[]" if "|" in item else f"{item}[]"
    if kind == "object":
        if "properties" in node:
            return _object(node)
        values = node.get("additionalProperties") or next(iter(node["patternProperties"].values()))
        return f"Record<string, {_ts(values)}>"
    raise ValueError(f"unsupported schema node: {node}")


def _object(node: dict[str, Any]) -> str:
    required = set(node.get("required", []))
    lines = []
    for name, prop in node["properties"].items():
        mark = "" if name in required else "?"
        lines.append(f"  {name}{mark}: {_ts(prop)};")
    return "{\n" + "\n".join(lines) + "\n}"


def render_types() -> str:
    schema = WidgetSpec.model_json_schema()
    defs: dict[str, Any] = schema.pop("$defs", {})
    out = [_HEADER]
    for name in sorted(defs):
        out.append(f"export interface {name} {_object(defs[name])}\n")
    out.append(f"export interface WidgetSpec {_object(schema)}\n")
    return "\n".join(out)


def main() -> None:
    TYPES_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(render_schema(), encoding="utf-8", newline="\n")
    TYPES_PATH.write_text(render_types(), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
