"""Jira payload to raw record fields (REQ-004, REQ-077).

Each mapper builds a new flat dict from named fields only. Worklogs, comments, attachments,
issue links, the changelog beyond status transitions and every display name or email never
enter the result, and `ALLOWLISTS` repeats the same names for the single raw write path.
"""

from collections.abc import Collection, Iterator, Mapping
from typing import Any

# Constant, not configuration: the TAL project is never synced (REQ-004, REQ-077).
EXCLUDED_PROJECT = "TAL"

ISSUE_FIELDS = frozenset(
    {
        "key",
        "project",
        "type",
        "status",
        "priority",
        "assignee_id",
        "created",
        "updated",
        "resolved",
        "sprint_id",
        "epic_key",
    }
)
SPRINT_FIELDS = frozenset({"name", "state", "start", "end", "complete", "board_id"})
STATUS_CHANGE_FIELDS = frozenset({"issue_key", "from", "to", "changed_at", "author_id"})
ALLOWLISTS: Mapping[str, frozenset[str]] = {
    "issue": ISSUE_FIELDS,
    "sprint": SPRINT_FIELDS,
    "issue_status_change": STATUS_CHANGE_FIELDS,
}


def is_excluded(project_key: str) -> bool:
    return project_key.strip().upper() == EXCLUDED_PROJECT


def _name(node: Any) -> str | None:
    return node.get("name") if isinstance(node, Mapping) else None


def _sprint_id(value: Any) -> str | None:
    """The active sprint of the issue, else the latest one in the list."""
    if not isinstance(value, list):
        return None
    sprints = [s for s in value if isinstance(s, Mapping) and "id" in s]
    active = [s for s in sprints if s.get("state") == "active"]
    chosen = (active or sprints[-1:])[:1]
    return str(chosen[0]["id"]) if chosen else None


def _epic_key(parent: Any) -> str | None:
    if not isinstance(parent, Mapping):
        return None
    kind = _name(parent.get("fields", {}).get("issuetype"))
    key = parent.get("key")
    if kind != "Epic" or not isinstance(key, str) or is_excluded(key.rpartition("-")[0]):
        return None
    return key


def map_issue(raw: Mapping[str, Any], sprint_field: str) -> dict[str, Any]:
    fields = raw.get("fields") or {}
    assignee = fields.get("assignee")
    return {
        "key": raw.get("key"),
        "project": (fields.get("project") or {}).get("key"),
        "type": _name(fields.get("issuetype")),
        "status": _name(fields.get("status")),
        "priority": _name(fields.get("priority")),
        "assignee_id": assignee.get("accountId") if isinstance(assignee, Mapping) else None,
        "created": fields.get("created"),
        "updated": fields.get("updated"),
        "resolved": fields.get("resolutiondate"),
        "sprint_id": _sprint_id(fields.get(sprint_field)),
        "epic_key": _epic_key(fields.get("parent")),
    }


def map_sprint(raw: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "name": raw.get("name"),
        "state": raw.get("state"),
        "start": raw.get("startDate"),
        "end": raw.get("endDate"),
        "complete": raw.get("completeDate"),
        "board_id": None if raw.get("originBoardId") is None else str(raw["originBoardId"]),
    }


def status_changes(raw: Mapping[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """(source_id, fields) per status transition in the embedded changelog; nothing else."""
    issue_id, key = str(raw.get("id", "")), raw.get("key")
    for history in (raw.get("changelog") or {}).get("histories") or []:
        for item in history.get("items") or []:
            if item.get("field") != "status":
                continue
            author = history.get("author")
            yield (
                f"{issue_id}-{history.get('id')}",
                {
                    "issue_key": key,
                    "from": item.get("fromString"),
                    "to": item.get("toString"),
                    "changed_at": history.get("created"),
                    "author_id": author.get("accountId") if isinstance(author, Mapping) else None,
                },
            )


def map_comment(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Live lookup only: body, created time and author account ID; no names or emails."""
    author = raw.get("author")
    return {
        "body": raw.get("body"),
        "created": raw.get("created"),
        "author_id": author.get("accountId") if isinstance(author, Mapping) else None,
    }


def map_attachment(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Live lookup only: the list entry without author and without the download URL."""
    return {
        "filename": raw.get("filename"),
        "size": raw.get("size"),
        "mime_type": raw.get("mimeType"),
        "created": raw.get("created"),
    }


def map_history(raw: Mapping[str, Any], limit: int = 500) -> dict[str, Any]:
    """Live lookup only: one changelog entry with text values cut to `limit` characters."""
    author = raw.get("author")

    def cut(value: Any) -> str | None:
        return None if value is None else str(value)[:limit]

    return {
        "created": raw.get("created"),
        "author_id": author.get("accountId") if isinstance(author, Mapping) else None,
        "items": [
            {
                "field": i.get("field"),
                "from": cut(i.get("fromString")),
                "to": cut(i.get("toString")),
            }
            for i in raw.get("items") or []
        ],
    }


def map_link(raw: Mapping[str, Any], selected: Collection[str]) -> dict[str, Any] | None:
    """Live lookup only: key, relation and status of the linked issue.

    None unless the linked issue is in a selected, non-TAL project.
    """
    kind = raw.get("type") or {}
    for side, relation in (("outwardIssue", "outward"), ("inwardIssue", "inward")):
        linked = raw.get(side)
        if not isinstance(linked, Mapping):
            continue
        key = str(linked.get("key", ""))
        project = key.rpartition("-")[0].upper()
        if is_excluded(project) or project not in selected:
            return None
        status = ((linked.get("fields") or {}).get("status") or {}).get("name")
        return {"key": key, "relation": kind.get(relation), "status": status}
    return None
