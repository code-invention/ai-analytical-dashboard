"""A synthetic connector for the sync tests: fixed pages, no network."""

from collections.abc import AsyncIterator, Mapping
from datetime import datetime
from typing import Any

from aiad.sync.access_check import AccessCheck
from aiad.sync.contract import ConnectorDescription, RawRecord, SyncPage

ALLOWLIST = frozenset({"key", "status"})


class FakeConnector:
    def __init__(self, source: str) -> None:
        self._description = ConnectorDescription(source, {"issue": ALLOWLIST})

    def describe(self) -> ConnectorDescription:
        return self._description

    async def check_access(self) -> AccessCheck:
        return AccessCheck(True, None, None, ())

    async def _pages(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        first = RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": "Open", "iban": "XX00"})
        second = RawRecord("issue", "SYN-2", {"key": "SYN-2", "status": "Done"})
        if cursor is None:
            yield SyncPage([first], "page-2")
        yield SyncPage([second], None)

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]:
        return self._pages(cursor)

    def incremental(self, cursor: str | None, since: datetime | None) -> AsyncIterator[SyncPage]:
        return self._pages(cursor)

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        return {"issue": frozenset({"SYN-1", "SYN-2"})}

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {"kind": kind, "ref": ref}
