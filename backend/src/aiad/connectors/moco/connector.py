"""MOCO connector for people, time, projects and finance (REQ-003, REQ-007, REQ-008, REQ-053).

Read-only: every call is a GET through `SourceClient`. The allowlists below are the only fields
that reach `raw` (REQ-077): no birthday, IBAN, address, salary, absence type or description.
A cursor is `<entity>:<page>:<window>`. The window (backfill `<from>:<to>` as ISO dates,
incremental `<since>` as `%Y%m%dT%H%M%SZ`, without colons) is fixed when the run starts, so a
restart on a later day resumes with the same window.
"""

from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import httpx
import structlog

from aiad.connectors.moco.areas import DEFAULT_ENTITIES
from aiad.sync.access_check import AccessCheck, Probe, run_probes
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage, require_utc
from aiad.sync.http import SourceClient

logger = structlog.get_logger()

SOURCE = "moco"
API = "/api/v1"
PAGE_SIZE = 100
BACKFILL_MONTHS = 24
# Fallback with no successful run yet: re-read what changed in the last N days (by modification
# time, so an edit to an old record is found); hashes skip unchanged rows.
INCREMENTAL_DAYS = 35

DESCRIPTION = ConnectorDescription(
    SOURCE,
    {
        "user": frozenset(
            {
                "id",
                "firstname",
                "lastname",
                "email",
                "active",
                "unit.id",
                "unit.name",
                "role.name",
            }
        ),
        "employment": frozenset({"id", "user.id", "weekly_target_hours", "from", "to"}),
        # The schedule's assignment (absence type) and comment are not listed on purpose.
        "absence": frozenset({"id", "date", "user.id"}),
        "time_entry": frozenset(
            {
                "id",
                "date",
                "hours",
                "billable",
                "project.id",
                "project.name",
                "task.id",
                "task.name",
                "user.id",
            }
        ),
        # No contact details (REQ-039): customer name only.
        "customer": frozenset({"id", "name", "active"}),
        "project": frozenset(
            {"id", "name", "active", "billable", "start_date", "finish_date", "customer.id"}
        ),
        "invoice": frozenset(
            {
                "id",
                "date",
                "due_date",
                "status",
                "net_total",
                "currency",
                "customer_id",
                "project_id",
            }
        ),
        "planned_billing": frozenset({"id", "date", "net_total", "currency", "project.id"}),
        # Derived from a project's task list and its budget.
        "task": frozenset({"id", "name", "billable", "project.id"}),
        "budget": frozenset({"id", "amount", "currency", "project.id"}),
        # One record per person and year from /account/internal_hourly_rates. The rate is not
        # listed, so `write_raw` keeps it out of raw.record; the mapper reads it from the page.
        "cost_rate": frozenset({"id", "year", "user.id"}),
    },
)
# Run order: people, customers and projects first, so later entities can reference them.
# Task and budget have no endpoint of their own; `_derive` builds them. Cost rates come last,
# so an account without access to them cannot stop the people and time sync.
_ENTITIES = (
    "user",
    "customer",
    "project",
    "employment",
    "absence",
    "time_entry",
    "invoice",
    "planned_billing",
    "cost_rate",
)
# MOCO lists these in one response, without paging.
_UNPAGED = frozenset({"cost_rate"})
_PATHS = {
    "user": "/users",
    "customer": "/companies",
    "project": "/projects",
    "employment": "/users/employments",
    "absence": "/schedules",
    "time_entry": "/activities",
    "invoice": "/invoices",
    "planned_billing": "/projects/payment_schedules",
    "cost_rate": "/account/internal_hourly_rates",
}
# Names the Admin reads in the access test messages (REQ-090).
_DISPLAY = {
    "user": "users",
    "customer": "customers",
    "project": "projects",
    "employment": "employments",
    "absence": "absences",
    "time_entry": "time entries",
    "invoice": "invoices",
    "planned_billing": "planned billing",
    "cost_rate": "cost rates",
}
# Date filter parameter names (lower, upper).
_RANGE = {
    "absence": ("from", "to"),
    "time_entry": ("from", "to"),
    "invoice": ("date_from", "date_to"),
    # Planned billing has no upper bound: future months are the point of a plan.
    "planned_billing": ("from", None),
}
_RETAINED = frozenset({"employment", "absence", "time_entry", "invoice", "planned_billing"})


_SINCE_FORMAT = "%Y%m%dT%H%M%SZ"


@dataclass(frozen=True)
class _Window:
    """Backfill: dated `start`..`end`. Incremental (`end` is None): changed after `start` (UTC)."""

    start: date | datetime
    end: date | None = None

    def encode(self) -> str:
        if isinstance(self.start, datetime):
            return self.start.strftime(_SINCE_FORMAT)
        return self.start.isoformat() + (f":{self.end.isoformat()}" if self.end else "")


class MocoConnector:
    def __init__(
        self,
        client: SourceClient,
        *,
        today: Callable[[], date] = lambda: datetime.now(UTC).date(),
        page_size: int = PAGE_SIZE,
        areas: frozenset[str] = DEFAULT_ENTITIES,
    ) -> None:
        self._client = client
        # Entities that are on; a request goes out only for these (REQ-086).
        self._entities = tuple(e for e in _ENTITIES if e in areas)
        self._today = today
        self._page_size = page_size

    def describe(self) -> ConnectorDescription:
        return DESCRIPTION

    async def check_access(self) -> AccessCheck:
        """One smallest read per entity that is on, on the path of the backfill (REQ-090)."""
        window = _Window(self._today(), self._today())

        def probe(entity: str) -> Probe:
            return lambda: self._request(entity, 1, window, per_page=1)

        return await run_probes([(_DISPLAY[e], probe(e)) for e in self._entities])

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        today = self._today()
        return self._run(cursor, _Window(_months_back(today, BACKFILL_MONTHS), today))

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        start = require_utc(since)
        if start is None:
            day = self._today() - timedelta(days=INCREMENTAL_DAYS)
            start = datetime.combine(day, time.min, UTC)
        return self._run(cursor, _Window(start.replace(microsecond=0)))

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        today = self._today()
        window = _Window(_months_back(today, BACKFILL_MONTHS), today)
        # Keys only for entities that are on: an off entity must not read as "all deleted".
        wanted = set(self._entities) | (
            {"task", "budget"} if "project" in self._entities else set()
        )
        ids: dict[str, set[str]] = {
            entity: set() for entity in DESCRIPTION.entities if entity in wanted
        }
        for entity in self._entities:
            page = 1
            while True:
                items = await self._fetch(entity, page, window)
                for record in self._records(entity, self._retained(entity, items, window)):
                    ids[record.entity].add(record.source_id)
                if len(items) < self._page_size or entity in _UNPAGED:
                    break
                page += 1
        return {entity: frozenset(found) for entity, found in ids.items()}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Fetch a time entry description or contact details on demand; never stored (REQ-039).

        A contact result keeps only what an answer needs. Home address and birthday stay out.
        """
        if kind not in ("time_entry_description", "contact") or not (
            ref.isascii() and ref.isdigit()
        ):
            raise ValueError("unsupported lookup")
        if kind == "contact":
            response = await self._client.get(f"{API}/contacts/people/{ref}")
            response.raise_for_status()
            return _contact(response.json())
        response = await self._client.get(f"{API}/activities/{ref}")
        response.raise_for_status()
        return {"description": response.json().get("description")}

    async def _run(self, cursor: str | None, fresh: _Window) -> AsyncIterator[SyncPage]:
        entity, page, resumed = _parse_cursor(cursor)
        entities = self._entities
        if entity not in entities:  # The cursor's area is off: continue with the next one on.
            later = [e for e in entities if _ENTITIES.index(e) > _ENTITIES.index(entity)]
            if not later:
                return
            entity, page = later[0], 1
        # Keep the cursor's window only if it has the shape of this run (backfill vs incremental).
        window = resumed if resumed and (resumed.end is None) == (fresh.end is None) else fresh
        tail = window.encode()
        for index in range(entities.index(entity), len(entities)):
            entity = entities[index]
            while True:
                items = await self._fetch(entity, page, window)
                logger.info("moco_page_fetched", entity=entity, page=page, records=len(items))
                kept = self._retained(entity, items, window)
                records = self._records(entity, kept)
                more = len(items) >= self._page_size and entity not in _UNPAGED
                if more:
                    next_cursor: str | None = f"{entity}:{page + 1}:{tail}"
                elif index + 1 < len(entities):
                    next_cursor = f"{entities[index + 1]}:1:{tail}"
                else:
                    next_cursor = None
                yield SyncPage(records, next_cursor)
                if not more:
                    break
                page += 1
            page = 1

    def _records(self, entity: str, items: list[dict[str, Any]]) -> list[RawRecord]:
        if entity == "cost_rate":
            return _cost_rates(items)
        records = [RawRecord(entity, str(item["id"]), item) for item in items]
        for item in items:
            records.extend(_derive(entity, item))
        return records

    def _retained(
        self, entity: str, items: list[dict[str, Any]], window: _Window
    ) -> list[dict[str, Any]]:
        """Keep records inside retention: employments and incremental runs have no date bound."""
        if entity not in _RETAINED:
            return items
        if window.end is None:
            today = self._today()
            start, end = _months_back(today, BACKFILL_MONTHS), today
        else:
            start, end = window.start, window.end
        first = start.isoformat()
        if entity == "planned_billing":  # Future months are the point of a plan.
            return [i for i in items if str(i.get("date", "")) >= first]
        last = (
            end.isoformat()
            if entity in ("time_entry", "invoice")
            else date(end.year, 12, 31).isoformat()
        )
        if entity == "employment":
            # A contract counts while it overlaps the window; no end date means it is still open.
            return [
                i
                for i in items
                if str(i.get("from", "")) <= last and (i.get("to") or last) >= first
            ]
        return [item for item in items if first <= str(item.get("date", "")) <= last]

    async def _fetch(self, entity: str, page: int, window: _Window) -> list[dict[str, Any]]:
        response = await self._request(entity, page, window)
        response.raise_for_status()
        items = response.json()
        if not isinstance(items, list):
            raise ValueError(f"unexpected {entity} response shape")
        return items

    async def _request(
        self, entity: str, page: int, window: _Window, per_page: int | None = None
    ) -> httpx.Response:
        params: dict[str, Any] = {}
        if entity not in _UNPAGED:
            params |= {"page": page, "per_page": per_page or self._page_size}
        # Archived users, clients and projects still own time entries and invoices in the window.
        if entity in ("user", "customer", "project", "cost_rate"):
            params["include_archived"] = "true"
        if entity == "customer":
            params["type"] = "customer"
        if entity == "cost_rate":
            # The endpoint has no change filter: read the years of the window every run.
            last = (window.end or self._today()).year
            params["years"] = ",".join(str(y) for y in range(last - 2, last + 1))
        elif window.end is None:
            # All four endpoints take MOCO's global `updated_after` filter (UTC).
            since = _as_utc(window.start)
            params["updated_after"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        elif entity in _RANGE:
            # Absences are kept for the rolling window plus the current year (architecture).
            end = date(window.end.year, 12, 31) if entity == "absence" else window.end
            lower, upper = _RANGE[entity]
            params[lower] = window.start.isoformat()
            if upper:
                params[upper] = end.isoformat()
        return await self._client.get(f"{API}{_PATHS[entity]}", params=params)


def _derive(entity: str, item: dict[str, Any]) -> list[RawRecord]:
    """Records with no endpoint of their own: the tasks and the budget of a project."""
    if entity == "project":
        project = {"id": item["id"]}
        derived = [
            RawRecord(
                "task",
                str(task["id"]),
                {**task, "project": project},
            )
            for task in item.get("tasks") or []
        ]
        if item.get("budget") is not None:
            derived.append(
                RawRecord(
                    "budget",
                    str(item["id"]),
                    {
                        "id": item["id"],
                        "amount": item["budget"],
                        "currency": item.get("currency"),
                        "project": project,
                    },
                )
            )
        return derived
    return []


def _cost_rates(items: list[dict[str, Any]]) -> list[RawRecord]:
    """One record per person and year; the rate rides in the payload but is not allowlisted."""
    return [
        RawRecord(
            "cost_rate",
            f"{person['id']}-{rate['year']}",
            {
                "id": f"{person['id']}-{rate['year']}",
                "user": {"id": person["id"]},
                "year": rate["year"],
                "rate": rate["rate"],
            },
        )
        for person in items
        for rate in person.get("rates") or []
        if rate.get("rate") is not None
    ]


def _parse_cursor(cursor: str | None) -> tuple[str, int, _Window | None]:
    if cursor is None:
        return _ENTITIES[0], 1, None
    entity, page, *rest = cursor.split(":")
    if entity not in _ENTITIES or not (page.isascii() and page.isdigit()):
        raise ValueError("invalid cursor")
    if int(page) < 1:
        raise ValueError("invalid cursor")
    if not rest:  # Cursor from before windows were stored: the caller uses a fresh window.
        return entity, int(page), None
    try:
        if len(rest) == 1 and "-" not in rest[0]:
            since = datetime.strptime(rest[0], _SINCE_FORMAT).replace(tzinfo=UTC)
            return entity, int(page), _Window(since)
        dates = [date.fromisoformat(part) for part in rest]
    except ValueError:
        raise ValueError("invalid cursor") from None
    if len(dates) == 1:  # Old incremental form: that day, 00:00 UTC.
        return entity, int(page), _Window(datetime.combine(dates[0], time.min, UTC))
    if len(dates) != 2:
        raise ValueError("invalid cursor")
    return entity, int(page), _Window(dates[0], dates[1])


def _months_back(today: date, months: int) -> date:
    total = today.year * 12 + today.month - 1 - months
    year, month = divmod(total, 12)
    first = date(year, month + 1, 1)
    # Clamp the day, for example 31 March minus one month.
    next_month = date(year + (month == 11), (month + 1) % 12 + 1, 1)
    return first.replace(day=min(today.day, (next_month - first).days))


def _as_utc(start: date | datetime) -> datetime:
    return start if isinstance(start, datetime) else datetime.combine(start, time.min, UTC)


def _contact(data: Mapping[str, Any]) -> dict[str, Any]:
    company = data.get("company")
    parts = (data.get("firstname"), data.get("lastname"))
    return {
        "name": " ".join(p for p in parts if p) or None,
        "position": data.get("job_position"),
        "company": company.get("name") if isinstance(company, Mapping) else None,
        "work_email": data.get("work_email"),
        "work_phone": data.get("work_phone"),
    }
