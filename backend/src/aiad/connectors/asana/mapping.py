"""Asana payload to raw record fields (REQ-098, REQ-077).

Each mapper builds a new flat dict from named fields only. The task name, notes, comments,
custom fields, attachments and every user detail are never requested (`opt_fields`) and never
mapped. The assignee is an ID only. A task keeps only its selected projects: `project_gids`
and `section_names` list them in the same order (an empty string for a task with no section).
"""

from collections.abc import Collection, Mapping
from typing import Any

PROJECT_OPT_FIELDS = (
    "gid", "name", "archived", "start_on", "due_on", "created_at", "modified_at",
)  # fmt: skip
TASK_OPT_FIELDS = (
    "gid", "assignee.gid", "resource_subtype", "completed", "completed_at", "created_at",
    "modified_at", "due_on", "memberships.project.gid", "memberships.section.name",
)  # fmt: skip

PROJECT_FIELDS = frozenset({"name", "archived", "start_on", "due_on", "created_at", "modified_at"})
TASK_FIELDS = frozenset(
    {
        "project_gids", "section_names", "assignee_gid", "resource_subtype", "completed",
        "completed_at", "created_at", "modified_at", "due_on",
    }
)  # fmt: skip
ALLOWLISTS: Mapping[str, frozenset[str]] = {"project": PROJECT_FIELDS, "task": TASK_FIELDS}


def map_project(raw: Mapping[str, Any]) -> dict[str, Any]:
    return {name: raw.get(name) for name in sorted(PROJECT_FIELDS)}


def _child(raw: Any, key: str) -> Mapping[str, Any]:
    value = raw.get(key) if isinstance(raw, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def map_task(raw: Mapping[str, Any], selected: Collection[str]) -> dict[str, Any]:
    """The allow-list fields of a task; memberships of a project that is not selected drop."""
    project_gids: list[str] = []
    section_names: list[str] = []
    memberships = raw.get("memberships")
    for membership in memberships if isinstance(memberships, list) else []:
        gid = _child(membership, "project").get("gid")
        if gid is None or str(gid) not in selected or str(gid) in project_gids:
            continue
        project_gids.append(str(gid))
        section_names.append(str(_child(membership, "section").get("name") or ""))
    assignee = _child(raw, "assignee").get("gid")
    return {
        "project_gids": project_gids,
        "section_names": section_names,
        "assignee_gid": str(assignee) if assignee is not None else None,
        "resource_subtype": raw.get("resource_subtype"),
        "completed": raw.get("completed"),
        "completed_at": raw.get("completed_at"),
        "created_at": raw.get("created_at"),
        "modified_at": raw.get("modified_at"),
        "due_on": raw.get("due_on"),
    }
