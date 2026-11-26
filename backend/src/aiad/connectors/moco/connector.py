"""MOCO connector for people, contracts, absences and time entries (REQ-003, REQ-007, REQ-008).

Read-only: every call is a GET through `SourceClient`. The allowlists below are the only fields
that reach `raw` (REQ-077): no birthday, IBAN, address, salary, absence type or description.
A cursor is `<entity>:<page>`, so a restart resumes at the page after the last checkpoint.
"""

from collections.abc import AsyncIterator, Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog

from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage
from aiad.sync.http import SourceClient

logger = structlog.get_logger()

SOURCE = "moco"
API = "/api/v1"
PAGE_SIZE = 100
BACKFILL_MONTHS = 24
# MOCO has no change feed for these entities: refetch a recent window; hashes skip unchanged rows.
INCREMENTAL_DAYS = 35
ABSENCE_LOOKAHEAD_DAYS = 365

DESCRIPTION = ConnectorDescription(
    SOURCE,
    {
        "user": frozenset(
            {"id", "firstname", "lastname", "email", "active", "unit.id", "unit.name"}
        ),
        "employment": frozenset({"id", "user.id", "weekly_target_hours", "from", "to"}),
        # The schedule's assignment (absence type) and comment are not listed on purpose.
        "absence": frozenset({"id", "date", "user.id"}),
        "time_entry": frozenset(
            {"id", "date", "hours", "billable", "project.id", "task.id", "user.id"}
        ),
    },
)
# Entity order is the order of a run: people first, so later entities can reference them.
_ENTITIES = tuple(DESCRIPTION.entities)
_PATHS = {
    "user": "/users",
    "employment": "/users/employments",
    "absence": "/schedules",
    "time_entry": "/activities",
}
_DATED = frozenset({"absence", "time_entry"})


class MocoConnector:
    def __init__(
        self,
        client: SourceClient,
        *,
        today: Callable[[], date] = lambda: datetime.now(UTC).date(),
        page_size: int = PAGE_SIZE,
    ) -> None:
        self._client = client
        self._today = today
        self._page_size = page_size

    def describe(self) -> ConnectorDescription:
        return DESCRIPTION

    async def test_connection(self) -> bool:
        response = await self._client.get(f"{API}/users", params={"page": 1})
        return response.is_success

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        today = self._today()
        return self._run(cursor, _months_back(today, BACKFILL_MONTHS), today)

    def incremental(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        today = self._today()
        return self._run(cursor, today - timedelta(days=INCREMENTAL_DAYS), today)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        today = self._today()
        start = _months_back(today, BACKFILL_MONTHS)
        ids: dict[str, set[str]] = {entity: set() for entity in _ENTITIES}
        for entity in _ENTITIES:
            page = 1
            while True:
                items = await self._fetch(entity, page, start, today)
                ids[entity].update(str(item["id"]) for item in items)
                if len(items) < self._page_size:
                    break
                page += 1
        return {entity: frozenset(found) for entity, found in ids.items()}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        """Fetch a time entry description on demand; it is never stored (REQ-039)."""
        if kind != "time_entry_description" or not ref.isdigit():
            raise ValueError("unsupported lookup")
        response = await self._client.get(f"{API}/activities/{ref}")
        response.raise_for_status()
        return {"description": response.json().get("description")}

    async def _run(self, cursor: str | None, start: date, today: date) -> AsyncIterator[SyncPage]:
        entity, page = _parse_cursor(cursor)
        for index in range(_ENTITIES.index(entity), len(_ENTITIES)):
            entity = _ENTITIES[index]
            while True:
                items = await self._fetch(entity, page, start, today)
                logger.info("moco_page_fetched", entity=entity, page=page, records=len(items))
                records = [RawRecord(entity, str(item["id"]), item) for item in items]
                more = len(items) >= self._page_size
                if more:
                    next_cursor: str | None = f"{entity}:{page + 1}"
                elif index + 1 < len(_ENTITIES):
                    next_cursor = f"{_ENTITIES[index + 1]}:1"
                else:
                    next_cursor = None
                yield SyncPage(records, next_cursor)
                if not more:
                    break
                page += 1
            page = 1

    async def _fetch(
        self, entity: str, page: int, start: date, today: date
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"page": page}
        if entity == "user":
            params["include_archived"] = "true"
        if entity in _DATED:
            end = today + timedelta(days=ABSENCE_LOOKAHEAD_DAYS if entity == "absence" else 0)
            params |= {"from": start.isoformat(), "to": end.isoformat()}
        response = await self._client.get(f"{API}{_PATHS[entity]}", params=params)
        response.raise_for_status()
        items = response.json()
        if not isinstance(items, list):
            raise ValueError(f"unexpected {entity} response shape")
        return items


def _parse_cursor(cursor: str | None) -> tuple[str, int]:
    if cursor is None:
        return _ENTITIES[0], 1
    entity, _, page = cursor.partition(":")
    if entity not in DESCRIPTION.entities or not page.isdigit() or int(page) < 1:
        raise ValueError("invalid cursor")
    return entity, int(page)


def _months_back(today: date, months: int) -> date:
    total = today.year * 12 + today.month - 1 - months
    year, month = divmod(total, 12)
    first = date(year, month + 1, 1)
    # Clamp the day, for example 31 March minus one month.
    next_month = date(year + (month == 11), (month + 1) % 12 + 1, 1)
    return first.replace(day=min(today.day, (next_month - first).days))
