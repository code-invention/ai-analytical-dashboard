"""Asana payload to raw record fields (REQ-098, REQ-077).

Each mapper builds a new flat dict from named fields only. The task name, notes, comments,
custom fields, attachments and every user detail are never requested (`opt_fields`) and never
mapped. The assignee is an ID only. A task keeps only the IDs of its selected projects.

The projects of a task come from `projects`, not from `memberships`: the section in a
membership needs a sections scope that Asana does not give to OAuth apps, so a request for it
fails with a 403 (AIAD-527). AIAD stores no section name.
"""

from collections.abc import Collection, Mapping
from typing import Any

PROJECT_OPT_FIELDS = (
    "gid", "name", "archived", "start_on", "due_on", "created_at", "modified_at",
)  # fmt: skip
TASK_OPT_FIELDS = (
    "gid", "assignee.gid", "resource_subtype", "completed", "completed_at", "created_at",
    "modified_at", "due_on", "projects.gid",
)  # fmt: skip

PROJECT_FIELDS = frozenset({"name", "archived", "start_on", "due_on", "created_at", "modified_at"})
TASK_FIELDS = frozenset(
    {
        "project_gids", "assignee_gid", "resource_subtype", "completed", "completed_at",
        "created_at", "modified_at", "due_on",
    }
)  # fmt: skip
ALLOWLISTS: Mapping[str, frozenset[str]] = {"project": PROJECT_FIELDS, "task": TASK_FIELDS}


def map_project(raw: Mapping[str, Any]) -> dict[str, Any]:
    return {name: raw.get(name) for name in sorted(PROJECT_FIELDS)}


def _child(raw: Any, key: str) -> Mapping[str, Any]:
    value = raw.get(key) if isinstance(raw, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def map_task(raw: Mapping[str, Any], selected: Collection[str]) -> dict[str, Any]:
    """The allow-list fields of a task; a project that is not selected drops."""
    project_gids: list[str] = []
    projects = raw.get("projects")
    for project in projects if isinstance(projects, list) else []:
        gid = project.get("gid") if isinstance(project, Mapping) else None
        if gid is None or str(gid) not in selected or str(gid) in project_gids:
            continue
        project_gids.append(str(gid))
    assignee = _child(raw, "assignee").get("gid")
    return {
        "project_gids": project_gids,
        "assignee_gid": str(assignee) if assignee is not None else None,
        "resource_subtype": raw.get("resource_subtype"),
        "completed": raw.get("completed"),
        "completed_at": raw.get("completed_at"),
        "created_at": raw.get("created_at"),
        "modified_at": raw.get("modified_at"),
        "due_on": raw.get("due_on"),
    }
