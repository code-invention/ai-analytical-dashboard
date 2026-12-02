"""Map Jira records (source `jira`) from one page into `core` (REQ-004, REQ-016, REQ-077).

Input is filtered through the connector allowlist again, so an unfiltered payload cannot reach
`core`. Upserts are keyed on (tenant, source, source_id), so a re-run creates no duplicates.
Issues and status changes of the TAL project are skipped (REQ-004). Runs in the worker session,
which carries the tenant context (RLS). A link to a row of a later page stays NULL;
`map_deferred_jira_links` sets it at run end. Logs carry counts only.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import structlog
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.jira.connector import SOURCE
from aiad.connectors.jira.mapping import ALLOWLISTS, is_excluded
from aiad.model.core import Issue, IssueStatusChange, PersonIdentity, Project, Sprint
from aiad.model.raw import Record
from aiad.sync.contract import RawRecord
from aiad.sync.raw_writer import filter_payload

logger = structlog.get_logger()
# Bounds the rows linked per call.
_LINK_LIMIT = 1000
_KEY = ["tenant_id", "source", "source_id"]

Payload = Mapping[str, Any]


@dataclass
class CoreCounts:
    upserted: int = 0
    # Records that cannot fill a NOT NULL column, or that belong to the excluded project.
    skipped: int = 0


def _text(payload: Payload, field: str) -> str | None:
    value = payload.get(field)
    return (value.strip() or None) if isinstance(value, str) else None


def _when(payload: Payload, field: str) -> datetime | None:
    """A Jira time such as 2026-11-30T10:15:00.000+0100; a bad or zone-less value is unknown."""
    value = payload.get(field)
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def _day(payload: Payload, field: str) -> date | None:
    moment = _when(payload, field)
    return moment.astimezone(UTC).date() if moment else None


def _project_of(issue_key: str) -> str:
    return issue_key.rpartition("-")[0]


async def _upsert(
    session: AsyncSession, model: Any, rows: Sequence[dict[str, Any]], columns: Sequence[str]
) -> None:
    if not rows:
        return
    stmt = insert(model).values(list(rows))
    if not columns:
        await session.execute(stmt.on_conflict_do_nothing(index_elements=_KEY))
        return
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=_KEY, set_={c: getattr(stmt.excluded, c) for c in columns}
        )
    )


async def _ids(
    session: AsyncSession, tenant_id: str, model: type[Project] | type[Sprint], refs: set[str]
) -> dict[str, uuid.UUID]:
    if not refs:
        return {}
    query = select(model.source_id, model.id).where(
        model.tenant_id == tenant_id, model.source == SOURCE, model.source_id.in_(refs)
    )
    return {k: v for k, v in (await session.execute(query)).all()}


async def _people(session: AsyncSession, tenant_id: str, refs: set[str]) -> dict[str, uuid.UUID]:
    if not refs:
        return {}
    query = select(PersonIdentity.external_id, PersonIdentity.person_id).where(
        PersonIdentity.tenant_id == tenant_id,
        PersonIdentity.source == SOURCE,
        PersonIdentity.external_id.in_(refs),
    )
    return {k: v for k, v in (await session.execute(query)).all()}


async def _issues_by_key(
    session: AsyncSession, tenant_id: str, keys: set[str]
) -> dict[str, uuid.UUID]:
    if not keys:
        return {}
    query = select(Issue.issue_key, Issue.id).where(
        Issue.tenant_id == tenant_id, Issue.source == SOURCE, Issue.issue_key.in_(keys)
    )
    return {k: v for k, v in (await session.execute(query)).all()}


def _issue_fields(payload: Payload) -> dict[str, Any] | None:
    """The NOT NULL columns of an issue; None when one is missing or the project is excluded."""
    key, status = _text(payload, "key"), _text(payload, "status")
    created, project = _when(payload, "created"), _text(payload, "project")
    if key is None or status is None or created is None:
        return None
    if is_excluded(_project_of(key)) or (project is not None and is_excluded(project)):
        return None
    return {"issue_key": key, "status": status, "created_at": created, "project": project}


async def map_jira(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Write one page into core: sprints, projects, issues, then status changes."""
    # Keyed by source ID: the last record of a repeated key wins, as in write_raw.
    items: dict[str, dict[str, dict[str, Any]]] = {e: {} for e in ALLOWLISTS}
    for record in records:
        allowlist = ALLOWLISTS.get(record.entity)
        if allowlist is None:
            raise ValueError(f"jira does not map entity {record.entity!r}")
        items[record.entity][record.source_id] = filter_payload(allowlist, dict(record.payload))

    counts = CoreCounts()
    key = {"tenant_id": tenant_id, "source": SOURCE}

    sprint_rows = [
        {
            **key,
            "source_id": i,
            "name": name,
            "state": _text(p, "state"),
            "start_date": _day(p, "start"),
            "end_date": _day(p, "end"),
        }
        for i, p in items["sprint"].items()
        if (name := _text(p, "name"))
    ]
    counts.skipped += len(items["sprint"]) - len(sprint_rows)
    # project_id is left out: the run end sets it.
    await _upsert(session, Sprint, sprint_rows, ["name", "state", "start_date", "end_date"])

    issues = {i: f for i, p in items["issue"].items() if (f := _issue_fields(p))}
    counts.skipped += len(items["issue"]) - len(issues)
    # The project name is not in the allowlist, so the key stands in for it.
    project_keys = {f["project"] for f in issues.values() if f["project"]}
    project_rows = [{**key, "source_id": k, "name": k} for k in sorted(project_keys)]
    await _upsert(session, Project, project_rows, [])
    projects = await _ids(session, tenant_id, Project, project_keys)
    sprint_refs = {s for i in issues if (s := _text(items["issue"][i], "sprint_id"))}
    sprints = await _ids(session, tenant_id, Sprint, sprint_refs)
    assignees = {a for i in issues if (a := _text(items["issue"][i], "assignee_id"))}
    people = await _people(session, tenant_id, assignees)
    issue_rows = []
    for i, fields in issues.items():
        p = items["issue"][i]
        issue_rows.append(
            {
                **key,
                "source_id": i,
                "issue_key": fields["issue_key"],
                "issue_type": _text(p, "type"),
                "status": fields["status"],
                "created_at": fields["created_at"],
                "resolved_at": _when(p, "resolved"),
                "project_id": projects.get(fields["project"] or ""),
                "sprint_id": sprints.get(_text(p, "sprint_id") or ""),
                "assignee_id": people.get(_text(p, "assignee_id") or ""),
            }
        )
    issue_columns = [
        "issue_key",
        "issue_type",
        "status",
        "created_at",
        "resolved_at",
        "project_id",
        "sprint_id",
        "assignee_id",
    ]
    await _upsert(session, Issue, issue_rows, issue_columns)

    wanted = {
        k
        for p in items["issue_status_change"].values()
        if (k := _text(p, "issue_key")) and not is_excluded(_project_of(k))
    }
    known = await _issues_by_key(session, tenant_id, wanted)
    change_rows = []
    for i, p in items["issue_status_change"].items():
        issue_key = _text(p, "issue_key")
        to_status, changed_at = _text(p, "to"), _when(p, "changed_at")
        if issue_key is None or to_status is None or changed_at is None:
            continue
        if issue_key not in known:
            continue
        change_rows.append(
            {
                **key,
                "source_id": i,
                "issue_id": known[issue_key],
                "from_status": _text(p, "from"),
                "to_status": to_status,
                "changed_at": changed_at,
            }
        )
    counts.skipped += len(items["issue_status_change"]) - len(change_rows)
    change_columns = ["issue_id", "from_status", "to_status", "changed_at"]
    await _upsert(session, IssueStatusChange, change_rows, change_columns)

    counts.upserted = len(sprint_rows) + len(issue_rows) + len(change_rows)
    if counts.skipped:
        logger.info("jira_records_skipped", skipped=counts.skipped)
    return counts


async def map_deferred_jira_links(
    session: AsyncSession, tenant_id: str, *, limit: int = _LINK_LIMIT
) -> int:
    """Set the links a page left NULL because the target came on a later page; once per run."""
    linked = 0
    # Inner join on the sprint: only issues that can link now, so the others never use the limit.
    issue_query = (
        select(Issue.id, Sprint.id)
        .join(
            Record,
            (Record.tenant_id == Issue.tenant_id)
            & (Record.source == Issue.source)
            & (Record.source_id == Issue.source_id)
            & (Record.entity == "issue"),
        )
        .join(
            Sprint,
            (Sprint.tenant_id == Issue.tenant_id)
            & (Sprint.source == Issue.source)
            & (Sprint.source_id == Record.payload["sprint_id"].astext),
        )
        .where(Issue.tenant_id == tenant_id, Issue.source == SOURCE, Issue.sprint_id.is_(None))
        .order_by(Issue.source_id)
        .limit(limit)
    )
    for issue_id, sprint_id in (await session.execute(issue_query)).all():
        await session.execute(update(Issue).where(Issue.id == issue_id).values(sprint_id=sprint_id))
        linked += 1

    # The project with the most issues in the sprint; ties go to the lowest project source ID.
    sprint_query = (
        select(Sprint.id, Project.id)
        .select_from(Issue)
        .join(Project, Project.id == Issue.project_id)
        .join(Sprint, Sprint.id == Issue.sprint_id)
        .where(Sprint.tenant_id == tenant_id, Sprint.source == SOURCE, Sprint.project_id.is_(None))
        .group_by(Sprint.id, Project.id, Project.source_id)
        .order_by(Sprint.id, func.count().desc(), Project.source_id)
        .ext(distinct_on(Sprint.id))
        .limit(limit)
    )
    for sprint_id, project_id in (await session.execute(sprint_query)).all():
        await session.execute(
            update(Sprint).where(Sprint.id == sprint_id).values(project_id=project_id)
        )
        linked += 1
    return linked
