"""Notion page to raw record fields (REQ-005, REQ-077).

Each mapper builds a new flat dict from named properties only. Free-text properties, people
names and emails, and page bodies never enter the result; people are kept as Notion user IDs.
`ALLOWLISTS` repeats the same names for the single raw write path.

Known limit: `map_project` drops a client link only when the target page is itself on the
excluded list, not when it is a child of one. Only the target page ID is kept, never content.
"""

from collections.abc import Collection, Mapping
from typing import Any

from aiad.admin.excluded_pages import normalize_page_id

PROJECT_FIELDS = frozenset({"name", "client_ids", "status", "team_ids", "roles", "last_edited"})
CLIENT_FIELDS = frozenset({"name", "status", "website", "industry", "last_edited"})
DOCUMENT_FIELDS = frozenset({"title", "url", "last_edited", "kind", "parent_type", "parent_id"})
ALLOWLISTS: Mapping[str, frozenset[str]] = {
    "project": PROJECT_FIELDS,
    "client": CLIENT_FIELDS,
    "document": DOCUMENT_FIELDS,
}


def source_id(value: Any) -> str | None:
    """Canonical ID of an ID that Notion returned, or None if it is not one.

    Lenient on purpose: this reads API data. The excluded list is never read this way.
    """
    if not isinstance(value, str):
        return None
    try:
        return normalize_page_id(value)
    except ValueError:
        return None


def _prop(page: Mapping[str, Any], name: str, *types: str) -> Mapping[str, Any]:
    prop = (page.get("properties") or {}).get(name)
    if isinstance(prop, Mapping) and prop.get("type") in types:
        return prop
    return {}


REDACTED = "[excluded page]"


def plain_text(parts: Any, excluded: Collection[str]) -> str | None:
    """Join rich text; a mention of an excluded page is replaced, so its title cannot leak."""
    if not isinstance(parts, list):
        return None
    out: list[str] = []
    for part in parts:
        if not isinstance(part, Mapping):
            continue
        mention = part.get("mention")
        target = mention.get("page") if isinstance(mention, Mapping) else None
        if isinstance(target, Mapping) and source_id(target.get("id")) in excluded:
            out.append(REDACTED)
        else:
            out.append(str(part.get("plain_text", "")))
    return "".join(out).strip() or None


def title_of(page: Mapping[str, Any], excluded: Collection[str]) -> str | None:
    for prop in (page.get("properties") or {}).values():
        if isinstance(prop, Mapping) and prop.get("type") == "title":
            return plain_text(prop.get("title"), excluded)
    return None


def _option(page: Mapping[str, Any], name: str) -> str | None:
    prop = _prop(page, name, "status", "select")
    option = prop.get(prop.get("type", ""))
    return option.get("name") if isinstance(option, Mapping) else None


def _relation_ids(page: Mapping[str, Any], name: str, excluded: Collection[str]) -> list[str]:
    values = _prop(page, name, "relation").get("relation") or []
    ids = (source_id(v.get("id")) for v in values if isinstance(v, Mapping))
    # A link to an excluded page is data about that page, so it is dropped.
    return [i for i in ids if i is not None and i not in excluded]


def map_project(page: Mapping[str, Any], excluded: Collection[str]) -> dict[str, Any]:
    people = _prop(page, "Team", "people").get("people") or []
    roles = _prop(page, "Roles", "multi_select").get("multi_select") or []
    return {
        "name": title_of(page, excluded),
        "client_ids": _relation_ids(page, "Client", excluded),
        "status": _option(page, "Status"),
        "team_ids": [str(p["id"]) for p in people if isinstance(p, Mapping) and p.get("id")],
        "roles": [str(r["name"]) for r in roles if isinstance(r, Mapping) and r.get("name")],
        "last_edited": page.get("last_edited_time"),
    }


def map_client(page: Mapping[str, Any], excluded: Collection[str]) -> dict[str, Any]:
    return {
        "name": title_of(page, excluded),
        "status": _option(page, "Status"),
        "website": _prop(page, "Website", "url").get("url"),
        "industry": _option(page, "Industry"),
        "last_edited": page.get("last_edited_time"),
    }


def map_document(page: Mapping[str, Any], kind: str, excluded: Collection[str]) -> dict[str, Any]:
    parent = page.get("parent")
    parent_type = parent.get("type") if isinstance(parent, Mapping) else None
    parent_id = (
        source_id(parent.get(parent_type)) if parent_type and isinstance(parent, Mapping) else None
    )
    return {
        "title": title_of(page, excluded),
        "url": page.get("url"),
        "last_edited": page.get("last_edited_time"),
        "kind": kind,
        "parent_type": parent_type,
        "parent_id": parent_id,
    }
