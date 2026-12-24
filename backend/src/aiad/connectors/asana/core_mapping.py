"""Map Asana records (source `asana`) from one page into `core` (REQ-098, REQ-016).

A project goes to `core.project`. A task goes to `core.work_item`, and its selected projects go
to `core.work_item_project` (AIAD-532). A task does not go to `core.issue`: the issue aggregate
and `curated.v_project_risk` read every row of that table without a source filter, so an Asana
task there would change the Jira figures. A work item holds no name and no person: AIAD reads
no assignee from Asana (AIAD-540).

A run reads project after project: the project record, then its tasks. A task of two projects
comes once under each project, with the same list. So the link to a project that the run has
not read yet is written when the run reaches that project.

Input passes the connector allowlist again. Upserts are keyed on (tenant, source, source_id) and
leave `client_id` of a project alone, so an Admin link survives a re-import. Counts only in logs.
"""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.asana.connector import SOURCE
from aiad.connectors.asana.mapping import ALLOWLISTS
from aiad.model.core import Project, WorkItem
from aiad.sync.contract import RawRecord
from aiad.sync.raw_writer import filter_payload

# The status words of MOCO: an archived Asana project is "inactive".
ACTIVE, INACTIVE = "active", "inactive"

Payload = Mapping[str, Any]

# The links of the tasks of a page are written again, so a task that left a project loses it.
_UNLINK = text(
    "DELETE FROM core.work_item_project l USING core.work_item w"
    " WHERE l.tenant_id = :t AND w.tenant_id = l.tenant_id AND w.id = l.work_item_id"
    " AND w.source = :s AND w.source_id = ANY(CAST(:tasks AS text[]))"
)
# One (task, project) pair per element. A project that is not in core gives no link.
_LINK = text(
    "INSERT INTO core.work_item_project (tenant_id, work_item_id, project_id)"
    " SELECT w.tenant_id, w.id, p.id"
    " FROM unnest(CAST(:pair_tasks AS text[]), CAST(:pair_projects AS text[]))"
    " AS pair(task, project)"
    " JOIN core.work_item w ON w.tenant_id = :t AND w.source = :s AND w.source_id = pair.task"
    " JOIN core.project p ON p.tenant_id = :t AND p.source = :s AND p.source_id = pair.project"
    " ON CONFLICT DO NOTHING"
)


def _day(payload: Payload, field: str) -> date | None:
    value = payload.get(field)
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _when(payload: Payload, field: str) -> datetime | None:
    """An Asana time such as 2026-03-01T10:15:00.000Z; a bad or zone-less value is unknown."""
    value = payload.get(field)
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None
    return moment if moment and moment.tzinfo else None


def _project_row(tenant_id: str, source_id: str, payload: Payload) -> dict[str, Any] | None:
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        return None  # name is NOT NULL
    return {
        "tenant_id": tenant_id,
        "source": SOURCE,
        "source_id": source_id,
        "name": name.strip(),
        "status": INACTIVE if payload.get("archived") else ACTIVE,
        "start_date": _day(payload, "start_on"),
        "end_date": _day(payload, "due_on"),
    }


def _task_row(tenant_id: str, source_id: str, payload: Payload) -> dict[str, Any]:
    kind = payload.get("resource_subtype")
    return {
        "tenant_id": tenant_id,
        "source": SOURCE,
        "source_id": source_id,
        "kind": kind if isinstance(kind, str) else None,
        "completed": payload.get("completed") is True,
        "completed_at": _when(payload, "completed_at"),
        "created_at": _when(payload, "created_at"),
        "due_date": _day(payload, "due_on"),
    }


def _project_ids(payload: Payload) -> list[str]:
    gids = payload.get("project_gids")
    return [gid for gid in gids if isinstance(gid, str)] if isinstance(gids, list) else []


async def _upsert(
    session: AsyncSession, model: Any, rows: Mapping[str, dict[str, Any]], columns: Sequence[str]
) -> None:
    if not rows:
        return
    stmt = insert(model).values(list(rows.values()))
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["tenant_id", "source", "source_id"],
            set_={c: getattr(stmt.excluded, c) for c in columns},
        )
    )


async def map_asana(session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]) -> int:
    """Upsert the projects and the tasks of a page, then set the projects of each task.
    Returns the number of projects and tasks written."""
    projects: dict[str, dict[str, Any]] = {}
    tasks: dict[str, dict[str, Any]] = {}
    links: dict[str, list[str]] = {}
    for record in records:
        allowlist = ALLOWLISTS.get(record.entity)
        if allowlist is None:
            raise ValueError(f"asana does not map entity {record.entity!r}")
        payload = filter_payload(allowlist, dict(record.payload))
        if record.entity == "project":
            row = _project_row(tenant_id, record.source_id, payload)
            if row is not None:
                projects[record.source_id] = row
        else:
            tasks[record.source_id] = _task_row(tenant_id, record.source_id, payload)
            links[record.source_id] = _project_ids(payload)
    await _upsert(session, Project, projects, ("name", "status", "start_date", "end_date"))
    await _upsert(
        session, WorkItem, tasks, ("kind", "completed", "completed_at", "created_at", "due_date")
    )
    if tasks:
        scope = {"t": tenant_id, "s": SOURCE}
        await session.execute(_UNLINK, {**scope, "tasks": list(tasks)})
        pairs = [(task, project) for task, found in links.items() for project in found]
        if pairs:
            await session.execute(
                _LINK,
                {
                    **scope,
                    "pair_tasks": [task for task, _ in pairs],
                    "pair_projects": [project for _, project in pairs],
                },
            )
    return len(projects) + len(tasks)
