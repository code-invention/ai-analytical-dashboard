"""Notion page to raw record fields (REQ-005, REQ-077).

Each mapper builds a new flat dict from named properties only. Free-text properties, people
names and emails never enter the result; people are kept as Notion user IDs. From a project
page body only three sections enter (overview, success criteria, business value), each cleaned
and cut to 2,000 characters by `clean_section`; other page text does not. The Team table adds
names, roles and responsibilities (each cell cleaned and cut to 200 characters by `clean_cell`);
the contact email column is never read, and a cell that holds an email address is dropped.
In the Name cell only, a user mention gives its display name (never the user object).
`ALLOWLISTS` repeats the same names for the single raw write path.

Known limit: `map_project` drops a client link only when the target page is itself on the
excluded list, not when it is a child of one. Only the target page ID is kept, never content.
"""

import hashlib
from collections.abc import Collection, Iterator, Mapping, Sequence
from typing import Any

from aiad.admin.excluded_pages import normalize_page_id
from aiad.safe_text import TEAM_FIELDS, clean_section, clean_team
from aiad.safe_url import safe_url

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
# Field of a text section -> how its heading reads in the project page body.
SECTION_FIELDS = ("overview", "success_criteria", "business_value")
PROJECT_FIELDS = frozenset(
    {"name", "client_ids", "status", "team_ids", "roles", "last_edited", "start_date"}
    | set(SECTION_FIELDS)
    | {f"team.{f}" for f in TEAM_FIELDS}
    | {f"links.{key}" for key in LINK_PROPERTIES.values()}
)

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


def plain_text(parts: Any, user_names: bool = False) -> str | None:
    """Join rich text with every mention replaced.

    A mention carries the real title or name of its target (a child of an excluded page, a
    database, a person), so it is redacted whatever the target is. Date mentions are kept.
    With `user_names` (the Name cell of the Team table only) a user mention gives its display
    text without the leading "@"; the user object of the mention is never read.
    """
    if not isinstance(parts, list):
        return None
    out: list[str] = []
    for part in parts:
        if not isinstance(part, Mapping):
            continue
        mention = part.get("mention")
        if user_names and isinstance(mention, Mapping) and mention.get("type") == "user":
            out.append(str(part.get("plain_text", "")).strip().removeprefix("@"))
        elif isinstance(mention, Mapping) and mention.get("type") != "date":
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


_JOIN = "\n"
HEADINGS = ("heading_1", "heading_2", "heading_3")  # the index is the level
_LIST_ITEMS = frozenset({"bulleted_list_item", "numbered_list_item", "to_do"})
_TEXT_BLOCKS = frozenset({"paragraph", "quote", "callout"}) | _LIST_ITEMS


def _section_field(heading: str) -> str | None:
    name = " ".join(heading.lower().split())
    if name == "project overview":
        return "overview"
    if name == "success criteria":
        return "success_criteria"
    if name.startswith("business value"):
        return "business_value"
    return None


def _section_items(
    blocks: Sequence[Mapping[str, Any]],
) -> Iterator[tuple[str, Mapping[str, Any], str]]:
    """The text blocks inside a known section, as (field, block, text), in page order."""
    current: str | None = None
    for block in blocks:
        kind = str(block.get("type"))
        body = block.get(kind)
        text = plain_text(body.get("rich_text")) if isinstance(body, Mapping) else None
        if kind in HEADINGS:
            current = _section_field(text or "")
        elif current is not None and kind in _TEXT_BLOCKS and text:
            yield current, block, text


def nested_parents(blocks: Sequence[Mapping[str, Any]]) -> list[str]:
    """IDs of the list items inside a known section that have nested children (REQ-005)."""
    ids = []
    for _, block, _ in _section_items(blocks):
        child_id = source_id(block.get("id"))
        if block.get("type") in _LIST_ITEMS and block.get("has_children") is True and child_id:
            ids.append(child_id)
    return ids


def page_sections(
    blocks: Sequence[Mapping[str, Any]],
    children: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
) -> dict[str, str | None]:
    """The three text sections of a project page body (REQ-005).

    A section starts at a heading with a known name and ends at the next heading. Paragraph
    text is kept; a list item is one line that starts with "- ". `children` maps the ID of a
    list item to its child blocks (one level): a nested list item is a line that starts with
    two spaces and "- ", a nested paragraph a line that starts with two spaces. Other blocks
    and deeper levels are ignored. A missing or empty section is None.
    """
    lines: dict[str, list[str]] = {f: [] for f in SECTION_FIELDS}
    for field, block, text in _section_items(blocks):
        if block.get("type") in _LIST_ITEMS:
            # Continuation lines of one item are indented, so the item stays one unit.
            lines[field].append("- " + text.replace(_JOIN, _JOIN + "  "))
            lines[field].extend(
                _nested_lines((children or {}).get(source_id(block.get("id")) or ""))
            )
        else:
            lines[field].append(text)
    return {f: clean_section(_JOIN.join(lines[f])) for f in SECTION_FIELDS}


def _nested_lines(blocks: Sequence[Mapping[str, Any]] | None) -> list[str]:
    out = []
    for block in blocks or []:
        kind = str(block.get("type"))
        body = block.get(kind)
        text = plain_text(body.get("rich_text")) if isinstance(body, Mapping) else None
        if kind not in _TEXT_BLOCKS or not text:
            continue
        if kind in _LIST_ITEMS:
            out.append("  - " + text.replace(_JOIN, _JOIN + "    "))
        else:
            out.append("  " + text.replace(_JOIN, _JOIN + "  "))
    return out


def team_table(rows: Sequence[Mapping[str, Any]], has_header: bool) -> list[dict[str, Any]] | None:
    """Role, name and responsibilities of the rows of a Team table (REQ-005, REQ-077).

    The header row maps the columns by name; without one nothing is stored. Other columns, the
    contact email included, are never read. A missing column gives null cells; no known column,
    or no row left, gives None. At most MAX_TEAM_ROWS rows, each cell cleaned by `clean_cell`.
    """
    if not has_header or not rows:
        return None

    def cells(row: Mapping[str, Any], names: int | None = None) -> list[str | None]:
        body = row.get("table_row")
        raw = body.get("cells") if isinstance(body, Mapping) else None
        if not isinstance(raw, list):
            return []
        return [plain_text(c, user_names=i == names) for i, c in enumerate(raw)]

    header = [" ".join((h or "").lower().split()) for h in cells(rows[0])]
    columns = {f: header.index(f) for f in TEAM_FIELDS if f in header}
    if not columns:
        return None
    items = []
    for row in rows[1:]:
        values = cells(row, columns.get("name"))
        items.append({f: values[i] if i < len(values) else None for f, i in columns.items()})
    return clean_team(items)


def team_payload(team: Sequence[Mapping[str, Any]] | None) -> dict[str, list[str | None]] | None:
    """The raw form: one list of strings per field, since the raw write keeps no objects."""
    if not team:
        return None
    return {f: [row.get(f) for row in team] for f in TEAM_FIELDS}


def map_project(
    page: Mapping[str, Any],
    excluded: Collection[str],
    client_property: str = "Client",
    sections: Mapping[str, str | None] | None = None,
    team: Sequence[Mapping[str, Any]] | None = None,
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
        **{f: clean_section((sections or {}).get(f)) for f in SECTION_FIELDS},
        "team": team_payload(clean_team(team)),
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
