"""Notion page to raw record fields (REQ-005, REQ-077).

Each mapper builds a new flat dict from named properties only. Free-text properties, people
names and emails, and page bodies never enter the result; people are kept as Notion user IDs.
`ALLOWLISTS` repeats the same names for the single raw write path.

Known limit: `map_project` drops a client link only when the target page is itself on the
excluded list, not when it is a child of one. Only the target page ID is kept, never content.
"""

import hashlib
from collections.abc import Collection, Mapping
from typing import Any
from urllib.parse import urlsplit

from aiad.admin.excluded_pages import normalize_page_id

# Notion property of a project row -> key in `links` (fixed; no config).
LINK_PROPERTIES = {
    "PRD": "prd",
    "Figma Design": "figma",
    "GitHub Backend": "githubBackend",
    "GitHub Frontend": "githubFrontend",
    "Project Board": "board",
    "Project Shared Folder": "sharedFolder",
    "Teams Channel": "teamsChannel",
}
PROJECT_FIELDS = frozenset(
    {"name", "client_ids", "status", "team_ids", "roles", "last_edited", "start_date"}
    | {f"links.{key}" for key in LINK_PROPERTIES.values()}
)
MAX_URL_LENGTH = 2048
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


REDACTED = "[mention]"


def plain_text(parts: Any) -> str | None:
    """Join rich text with every mention replaced.

    A mention carries the real title or name of its target (a child of an excluded page, a
    database, a person), so it is redacted whatever the target is. Date mentions are kept.
    """
    if not isinstance(parts, list):
        return None
    out: list[str] = []
    for part in parts:
        if not isinstance(part, Mapping):
            continue
        mention = part.get("mention")
        if isinstance(mention, Mapping) and mention.get("type") != "date":
            out.append(REDACTED)
        else:
            out.append(str(part.get("plain_text", "")))
    return "".join(out).strip() or None


def title_of(page: Mapping[str, Any]) -> str | None:
    for prop in (page.get("properties") or {}).values():
        if isinstance(prop, Mapping) and prop.get("type") == "title":
            return plain_text(prop.get("title"))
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


def _client_names(page: Mapping[str, Any], name: str) -> list[str]:
    """Client names of a select, multi-select, rich-text or title property; empty ones drop."""
    prop = _prop(page, name, "select", "multi_select", "rich_text", "title")
    kind = prop.get("type")
    if kind == "select":
        option = prop.get("select")
        names = [option.get("name")] if isinstance(option, Mapping) else []
    elif kind == "multi_select":
        names = [o.get("name") for o in prop.get("multi_select") or [] if isinstance(o, Mapping)]
    elif kind in ("rich_text", "title"):
        names = [plain_text(prop.get(kind))]
    else:
        names = []
    # A mention is redacted to a placeholder; a client named by it would be a fake shared client.
    return [n.strip() for n in names if isinstance(n, str) and n.strip() and REDACTED not in n]


def normalize_client_name(name: str) -> str:
    return " ".join(name.lower().split())


def client_source_id(database_id: str, name: str) -> str:
    """Stable ID of a client that only a project row names (no clients database)."""
    digest = hashlib.sha256(f"{database_id}:{normalize_client_name(name)}".encode()).hexdigest()
    return f"name:{digest[:32]}"


def safe_url(value: Any) -> str | None:
    """The URL if it is absolute http(s) with a host and not too long, else None.

    A personal OneDrive or SharePoint link holds a person's name in its path, so it is dropped.
    """
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or len(url) > MAX_URL_LENGTH:
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not host:
        return None
    if host.endswith("-my.sharepoint.com") and parts.path.lower().startswith("/personal/"):
        return None
    return url


def _link(page: Mapping[str, Any], name: str) -> str | None:
    """URL of a url, rich_text (first href, else the text) or files (first external) property."""
    prop = _prop(page, name, "url", "rich_text", "files")
    kind = prop.get("type")
    if kind == "url":
        return safe_url(prop.get("url"))
    if kind == "rich_text":
        parts = [p for p in prop.get("rich_text") or [] if isinstance(p, Mapping)]
        href = next((p["href"] for p in parts if p.get("href")), None)
        return safe_url(href if href else plain_text(parts))
    if kind == "files":
        for item in prop.get("files") or []:
            external = item.get("external") if isinstance(item, Mapping) else None
            if isinstance(external, Mapping) and external.get("url"):
                return safe_url(external["url"])
    return None


def _start_date(page: Mapping[str, Any]) -> str | None:
    date = _prop(page, "Start Date", "date").get("date")
    start = date.get("start") if isinstance(date, Mapping) else None
    return start[:10] if isinstance(start, str) and len(start) >= 10 else None


def map_project(
    page: Mapping[str, Any], excluded: Collection[str], client_property: str = "Client"
) -> dict[str, Any]:
    people = _prop(page, "Team", "people").get("people") or []
    roles = _prop(page, "Roles", "multi_select").get("multi_select") or []
    return {
        "name": title_of(page),
        "client_ids": _relation_ids(page, client_property, excluded),
        # Not a raw field: the connector turns names into client records and IDs.
        "client_names": _client_names(page, client_property),
        "status": _option(page, "Status"),
        "team_ids": [str(p["id"]) for p in people if isinstance(p, Mapping) and p.get("id")],
        "roles": [str(r["name"]) for r in roles if isinstance(r, Mapping) and r.get("name")],
        "last_edited": page.get("last_edited_time"),
        "start_date": _start_date(page),
        "links": {key: _link(page, name) for name, key in LINK_PROPERTIES.items()},
    }


def map_client(page: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "name": title_of(page),
        "status": _option(page, "Status"),
        "website": _prop(page, "Website", "url").get("url"),
        "industry": _option(page, "Industry"),
        "last_edited": page.get("last_edited_time"),
    }


def map_document(page: Mapping[str, Any], kind: str) -> dict[str, Any]:
    parent = page.get("parent")
    parent_type = parent.get("type") if isinstance(parent, Mapping) else None
    parent_id = (
        source_id(parent.get(parent_type)) if parent_type and isinstance(parent, Mapping) else None
    )
    return {
        "title": title_of(page),
        "url": page.get("url"),
        "last_edited": page.get("last_edited_time"),
        "kind": kind,
        "parent_type": parent_type,
        "parent_id": parent_id,
    }
