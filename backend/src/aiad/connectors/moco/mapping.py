"""Map MOCO records into `core` (REQ-003, REQ-077).

Input is filtered through the connector allowlist again here, so a caller that passes an
unfiltered payload still cannot reach `core` with a never-store field. Upserts are keyed on
(tenant, source, source_id), so a re-run creates no duplicates. Runs in the worker session,
which carries the tenant context (RLS).
"""

import uuid
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import structlog
from sqlalchemy import delete, exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from aiad.connectors.moco.connector import DESCRIPTION, SOURCE
from aiad.model.core import (
    Absence,
    Budget,
    Client,
    EmploymentContract,
    InternalCostRate,
    Invoice,
    Person,
    PersonIdentity,
    PlannedBilling,
    Project,
    Task,
    Team,
    TeamMember,
    TimeEntry,
)
from aiad.model.raw import Record
from aiad.sync.contract import RawRecord
from aiad.sync.raw_writer import filter_payload

logger = structlog.get_logger()
# Bounds the deferred time entries mapped again per call.
_RETRY_LIMIT = 1000

Item = tuple[str, dict[str, Any]]  # source_id, allowlisted payload
Ids = Mapping[str, uuid.UUID]
Payload = Mapping[str, Any]
Row = dict[str, Any]


@dataclass
class CoreCounts:
    upserted: int = 0
    # Rows whose person, project or task is not in core yet. A later run maps a deferred time entry
    # again from `raw.record` once its project and task exist (map_projects_finance writes them).
    deferred: int = 0


def person_name(user: Payload) -> str:
    return " ".join(part for part in (user.get("firstname"), user.get("lastname")) if part)


def _ref(payload: Payload, key: str) -> str | None:
    # Most records nest a reference (`project.id`); invoices carry it flat (`project_id`).
    value = (payload.get(key) or {}).get("id") or payload.get(f"{key}_id")
    return None if value is None else str(value)


def _contract_row(p: Payload, people: Ids, _projects: Ids, _tasks: Ids) -> Row | None:
    person_id = people.get(_ref(p, "user") or "")
    if person_id is None:
        return None
    return {
        "person_id": person_id,
        "valid_from": date.fromisoformat(p["from"]),
        "valid_to": date.fromisoformat(p["to"]) if p.get("to") else None,
        "weekly_target_hours": Decimal(str(p["weekly_target_hours"])),
    }


def _absence_row(p: Payload, people: Ids, _projects: Ids, _tasks: Ids) -> Row | None:
    # A schedule entry is one day; "absent" is the only fact kept (REQ-077).
    person_id = people.get(_ref(p, "user") or "")
    if person_id is None:
        return None
    day = date.fromisoformat(p["date"])
    return {"person_id": person_id, "starts_on": day, "ends_on": day}


def _entry_row(p: Payload, people: Ids, projects: Ids, tasks: Ids) -> Row | None:
    person_id = people.get(_ref(p, "user") or "")
    project_id = projects.get(_ref(p, "project") or "")
    task_ref = _ref(p, "task")
    task_id = tasks.get(task_ref) if task_ref else None
    if person_id is None or project_id is None or (task_ref and task_id is None):
        return None
    return {
        "person_id": person_id,
        "project_id": project_id,
        "task_id": task_id,
        "entry_date": date.fromisoformat(p["date"]),
        "hours": Decimal(str(p["hours"])),
        "billable": bool(p["billable"]),
    }


_PEOPLE_TIME = ("user", "employment", "absence", "time_entry")
Builder = Callable[[Payload, Ids, Ids, Ids], Row | None]
# entity, model, row builder, columns refreshed on conflict
_TARGETS: tuple[tuple[str, Any, Builder, tuple[str, ...]], ...] = (
    (
        "employment",
        EmploymentContract,
        _contract_row,
        ("person_id", "valid_from", "valid_to", "weekly_target_hours"),
    ),
    ("absence", Absence, _absence_row, ("person_id", "starts_on", "ends_on")),
    (
        "time_entry",
        TimeEntry,
        _entry_row,
        ("person_id", "project_id", "task_id", "entry_date", "hours", "billable"),
    ),
)


async def map_people_time(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Write one page of records into core; people are written before anything that needs them."""
    items: dict[str, list[Item]] = {entity: [] for entity in _PEOPLE_TIME}
    for record in records:
        allowlist = DESCRIPTION.entities.get(record.entity) if record.entity in items else None
        if allowlist is None:
            raise ValueError(f"moco does not map entity {record.entity!r}")
        items[record.entity].append(
            (record.source_id, filter_payload(allowlist, dict(record.payload)))
        )

    counts = CoreCounts(upserted=len(items["user"]))
    for source_id, user in items["user"]:
        await _upsert_user(session, tenant_id, source_id, user)

    dependants = [i for entity in ("employment", "absence", "time_entry") for i in items[entity]]
    entries = items["time_entry"]
    people = await _resolve(
        session,
        tenant_id,
        PersonIdentity.external_id,
        PersonIdentity.person_id,
        PersonIdentity.source,
        {r for _, p in dependants if (r := _ref(p, "user"))},
    )
    projects = await _resolve(
        session,
        tenant_id,
        Project.source_id,
        Project.id,
        Project.source,
        {r for _, p in entries if (r := _ref(p, "project"))},
    )
    tasks = await _resolve(
        session,
        tenant_id,
        Task.source_id,
        Task.id,
        Task.source,
        {r for _, p in entries if (r := _ref(p, "task"))},
    )

    for entity, model, build, columns in _TARGETS:
        rows: dict[str, Row] = {}
        stale: list[str] = []
        for source_id, payload in items[entity]:
            row = build(payload, people, projects, tasks)
            if row is None:
                counts.deferred += 1
                stale.append(source_id)
            else:
                key = {"tenant_id": tenant_id, "source": SOURCE, "source_id": source_id}
                rows[source_id] = key | row
        if rows:
            stmt = insert(model).values(list(rows.values()))
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["tenant_id", "source", "source_id"],
                    set_={c: getattr(stmt.excluded, c) for c in columns},
                )
            )
        counts.upserted += len(rows)
        if entity == "time_entry" and stale:
            # A known entry that moved to a project or task not in core must not keep old data;
            # it waits in the backlog for map_deferred_time_entries.
            await session.execute(
                delete(TimeEntry).where(
                    TimeEntry.tenant_id == tenant_id,
                    TimeEntry.source == SOURCE,
                    TimeEntry.source_id.in_(stale),
                )
            )
    if counts.deferred:
        logger.info("moco_records_deferred", deferred=counts.deferred)
    return counts


async def map_deferred_time_entries(
    session: AsyncSession, tenant_id: str, *, limit: int = _RETRY_LIMIT
) -> CoreCounts:
    """Map time entries an earlier run deferred; call once per run, not once per page.

    Only entries whose person, project and task now exist are selected, so entries that cannot be
    mapped yet never use up the limit and starve the rest. Each mapped entry leaves the backlog.
    """
    project, task, person = (Record.payload[k]["id"].astext for k in ("project", "task", "user"))
    query = (
        select(Record.source_id, Record.payload)
        .where(
            Record.tenant_id == tenant_id,
            Record.source == SOURCE,
            Record.entity == "time_entry",
            ~exists().where(
                TimeEntry.tenant_id == tenant_id,
                TimeEntry.source == SOURCE,
                TimeEntry.source_id == Record.source_id,
            ),
            exists().where(
                Project.tenant_id == tenant_id,
                Project.source == SOURCE,
                Project.source_id == project,
            ),
            exists().where(
                PersonIdentity.tenant_id == tenant_id,
                PersonIdentity.source == SOURCE,
                PersonIdentity.external_id == person,
            ),
            or_(
                task.is_(None),
                exists().where(
                    Task.tenant_id == tenant_id, Task.source == SOURCE, Task.source_id == task
                ),
            ),
        )
        .order_by(Record.source_id)
        .limit(limit)
    )
    pending = [
        RawRecord("time_entry", source_id, dict(payload))
        for source_id, payload in (await session.execute(query)).all()
    ]
    return await map_people_time(session, tenant_id, pending)


async def _resolve(
    session: AsyncSession,
    tenant_id: str,
    key: InstrumentedAttribute[str],
    value: InstrumentedAttribute[uuid.UUID],
    source: InstrumentedAttribute[str],
    refs: Collection[str],
) -> Ids:
    if not refs:
        return {}
    tenant = key.class_.tenant_id
    query = select(key, value).where(key.in_(refs), source == SOURCE, tenant == tenant_id)
    return {k: v for k, v in (await session.execute(query)).all()}


async def _upsert_user(
    session: AsyncSession, tenant_id: str, source_id: str, user: Payload
) -> None:
    fields = {"name": person_name(user), "email": user.get("email"), "active": user["active"]}
    found = await session.execute(
        select(PersonIdentity.person_id).where(
            PersonIdentity.tenant_id == tenant_id,
            PersonIdentity.source == SOURCE,
            PersonIdentity.external_id == source_id,
        )
    )
    person_id = found.scalar_one_or_none()
    if person_id is None:
        created = await session.execute(
            insert(Person).values(tenant_id=tenant_id, **fields).returning(Person.id)
        )
        new_id = created.scalar_one()
        won = await session.execute(
            insert(PersonIdentity)
            .values(
                tenant_id=tenant_id,
                person_id=new_id,
                source=SOURCE,
                external_id=source_id,
                email=fields["email"],
            )
            .on_conflict_do_nothing()
            .returning(PersonIdentity.person_id)
        )
        person_id = won.scalar_one_or_none()
        if person_id is None:
            # A concurrent run created the identity first: drop our person and use theirs.
            await session.execute(delete(Person).where(Person.id == new_id))
            found = await session.execute(
                select(PersonIdentity.person_id).where(
                    PersonIdentity.tenant_id == tenant_id,
                    PersonIdentity.source == SOURCE,
                    PersonIdentity.external_id == source_id,
                )
            )
            person_id = found.scalar_one()
    else:
        await session.execute(
            update(Person)
            .where(Person.tenant_id == tenant_id, Person.id == person_id)
            .values(**fields)
        )
        await session.execute(
            update(PersonIdentity)
            .where(
                PersonIdentity.tenant_id == tenant_id,
                PersonIdentity.source == SOURCE,
                PersonIdentity.external_id == source_id,
            )
            .values(email=fields["email"])
        )
    # The MOCO unit is the only team source in core for now, so the membership is replaced.
    await session.execute(
        delete(TeamMember).where(
            TeamMember.tenant_id == tenant_id, TeamMember.person_id == person_id
        )
    )
    unit = (user.get("unit") or {}).get("name")
    if unit:
        await session.execute(
            insert(Team).values(tenant_id=tenant_id, name=unit).on_conflict_do_nothing()
        )
        team = await session.execute(
            select(Team.id).where(Team.tenant_id == tenant_id, Team.name == unit)
        )
        await session.execute(
            insert(TeamMember)
            .values(tenant_id=tenant_id, team_id=team.scalar_one(), person_id=person_id)
            .on_conflict_do_nothing()
        )


# Projects and finance (AIAD-133). A builder gets the payload and the resolved core IDs by kind.
Refs = Mapping[str, Ids]
FinanceBuilder = Callable[[Payload, Refs], Row | None]


def _links(p: Payload, refs: Refs, **required: str) -> Row | None:
    """Core IDs for the payload's references; None if a referenced record is not in core yet."""
    row: Row = {}
    for column, kind in required.items():
        ref = _ref(p, kind)
        found = refs[kind].get(ref) if ref else None
        if ref and found is None:
            return None
        row[column] = found
    return row


def _required_link(p: Payload, refs: Refs, **required: str) -> Row | None:
    row = _links(p, refs, **required)
    return row if row and all(v is not None for v in row.values()) else None


def _money(value: Any) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _day(value: Any) -> date | None:
    return date.fromisoformat(value) if value else None


def _client_row(p: Payload, refs: Refs) -> Row | None:
    return {"name": p["name"], "active": bool(p.get("active", True))}


def _project_row(p: Payload, refs: Refs) -> Row | None:
    link = _links(p, refs, client_id="customer")
    if link is None:
        return None
    return link | {
        "name": p["name"],
        "status": "active" if p.get("active", True) else "inactive",
        "billable": bool(p.get("billable", True)),
        "start_date": _day(p.get("start_date")),
        "end_date": _day(p.get("finish_date")),
    }


def _task_row(p: Payload, refs: Refs) -> Row | None:
    link = _required_link(p, refs, project_id="project")
    if link is None:
        return None
    return link | {"name": p["name"], "billable": bool(p.get("billable", True))}


def _budget_row(p: Payload, refs: Refs) -> Row | None:
    link = _required_link(p, refs, project_id="project")
    if link is None:
        return None
    return link | {"budget_amount": _money(p.get("amount")), "currency": p.get("currency") or "EUR"}


def _invoice_row(p: Payload, refs: Refs) -> Row | None:
    link = _links(p, refs, client_id="customer", project_id="project")
    if link is None:
        return None
    return link | {
        "invoice_date": date.fromisoformat(p["date"]),
        "due_date": _day(p.get("due_date")),
        "status": p.get("status"),
        "net_amount": _money(p["net_total"]),
        "currency": p.get("currency") or "EUR",
    }


def _planned_row(p: Payload, refs: Refs) -> Row | None:
    link = _required_link(p, refs, project_id="project")
    if link is None:
        return None
    return link | {
        "period_month": date.fromisoformat(p["date"]).replace(day=1),
        "amount": _money(p["net_total"]),
        "currency": p.get("currency") or "EUR",
    }


def _cost_row(p: Payload, refs: Refs) -> Row | None:
    link = _required_link(p, refs, person_id="user")
    if link is None:
        return None
    return link | {
        "valid_from": date(int(p["year"]), 1, 1),
        "valid_to": date(int(p["year"]), 12, 31),
        "hourly_cost": _money(p["rate"]),
        "currency": "EUR",
    }


_SOURCE_KEY = ["tenant_id", "source", "source_id"]
_COST_KEY = ["tenant_id", "person_id", "valid_from"]
# entity, model, row builder, conflict key, columns refreshed on conflict; parents come first
_FINANCE: tuple[tuple[str, Any, FinanceBuilder, list[str], tuple[str, ...]], ...] = (
    ("customer", Client, _client_row, _SOURCE_KEY, ("name", "active")),
    (
        "project",
        Project,
        _project_row,
        _SOURCE_KEY,
        ("client_id", "name", "status", "billable", "start_date", "end_date"),
    ),
    ("task", Task, _task_row, _SOURCE_KEY, ("project_id", "name", "billable")),
    ("budget", Budget, _budget_row, _SOURCE_KEY, ("project_id", "budget_amount", "currency")),
    (
        "invoice",
        Invoice,
        _invoice_row,
        _SOURCE_KEY,
        ("client_id", "project_id", "invoice_date", "due_date", "status", "net_amount", "currency"),
    ),
    (
        "planned_billing",
        PlannedBilling,
        _planned_row,
        _SOURCE_KEY,
        ("project_id", "period_month", "amount", "currency"),
    ),
    # Internal cost rates have no source ID: a person has one rate per start date (REQ-053).
    ("cost_rate", InternalCostRate, _cost_row, _COST_KEY, ("valid_to", "hourly_cost", "currency")),
)


async def map_projects_finance(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Write clients, projects, tasks, budgets, invoices, planned billing and cost rates.

    Parents are written first within the call, so a project page maps its tasks and budget.
    A row whose client, project or person is not in core yet is counted as deferred.
    """
    items: dict[str, list[Item]] = {entity: [] for entity, *_ in _FINANCE}
    for record in records:
        allowlist = DESCRIPTION.entities.get(record.entity) if record.entity in items else None
        if allowlist is None:
            raise ValueError(f"moco does not map entity {record.entity!r}")
        if record.entity == "cost_rate":
            allowlist = allowlist | {"rate"}  # Mapped from the page; never written to raw.
        items[record.entity].append(
            (record.source_id, filter_payload(allowlist, dict(record.payload)))
        )

    counts = CoreCounts()
    for entity, model, build, conflict, columns in _FINANCE:
        if not items[entity]:
            continue
        refs = await _resolve_refs(session, tenant_id, [p for _, p in items[entity]])
        rows: dict[tuple[Any, ...], Row] = {}
        for source_id, payload in items[entity]:
            row = build(payload, refs)
            if row is None:
                counts.deferred += 1
                continue
            key = {"tenant_id": tenant_id}
            if conflict is _SOURCE_KEY:
                key |= {"source": SOURCE, "source_id": source_id}
            full = key | row
            # One row per conflict key in a statement, or PostgreSQL rejects the upsert.
            rows[tuple(full[k] for k in conflict)] = full
        if entity == "cost_rate" and rows:
            # The source lists every rate of a person: replace them, so a changed year leaves no
            # stale row. Rates before the oldest year read are kept.
            first_year = min(r["valid_from"] for r in rows.values())
            await session.execute(
                delete(InternalCostRate).where(
                    InternalCostRate.tenant_id == tenant_id,
                    InternalCostRate.person_id.in_({r["person_id"] for r in rows.values()}),
                    InternalCostRate.valid_from >= first_year,
                )
            )
        if rows:
            stmt = insert(model).values(list(rows.values()))
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=conflict, set_={c: getattr(stmt.excluded, c) for c in columns}
                )
            )
        counts.upserted += len(rows)
    if counts.deferred:
        logger.info("moco_records_deferred", deferred=counts.deferred)
    return counts


async def _resolve_refs(session: AsyncSession, tenant_id: str, payloads: Sequence[Payload]) -> Refs:
    """Core IDs of the customers, projects and people the payloads point to."""

    def refs(kind: str) -> set[str]:
        return {r for p in payloads if (r := _ref(p, kind))}

    return {
        "customer": await _resolve(
            session, tenant_id, Client.source_id, Client.id, Client.source, refs("customer")
        ),
        "project": await _resolve(
            session, tenant_id, Project.source_id, Project.id, Project.source, refs("project")
        ),
        "user": await _resolve(
            session,
            tenant_id,
            PersonIdentity.external_id,
            PersonIdentity.person_id,
            PersonIdentity.source,
            refs("user"),
        ),
    }


_PROJECT_BASE = frozenset({"customer", "project", "task", "budget"})


async def map_moco(
    session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]
) -> CoreCounts:
    """Map any mix of MOCO records, ordered so each row finds the rows it points to.

    Clients and projects come first (time entries need them), then people and time, then the
    rows that need people or projects: invoices, planned billing and internal cost rates.
    """
    first = [r for r in records if r.entity in _PROJECT_BASE]
    people = [r for r in records if r.entity in _PEOPLE_TIME]
    last = [r for r in records if r.entity not in _PROJECT_BASE and r.entity not in _PEOPLE_TIME]
    counts = CoreCounts()
    for mapper, group in (
        (map_projects_finance, first),
        (map_people_time, people),
        (map_projects_finance, last),
    ):
        done = await mapper(session, tenant_id, group)
        counts.upserted += done.upserted
        counts.deferred += done.deferred
    return counts
