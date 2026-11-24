"""The connector contract (REQ-001, architecture section 5).

A connector reads one source and returns records. It never writes to the database: the sync
core owns scheduling, cursors, run logs and the single raw write path (`write_raw`).
"""

from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class ConnectorDescription:
    """What a connector stores. `entities` maps entity name to its stored-field allowlist.

    The allowlist is data in the connector module, reviewed against the PII inventory
    (architecture section 9). Each field is a dotted path into the payload, for example
    `status` or `fields.summary`. `write_raw` stores only listed paths whose value is a scalar
    or a list of scalars; an object value is dropped, so list its leaf paths instead.
    Path segments must not contain a dot.
    """

    source: str
    entities: Mapping[str, frozenset[str]]

    def __post_init__(self) -> None:
        if not self.source or not self.entities:
            raise ValueError("a connector needs a source name and at least one entity")


@dataclass(frozen=True)
class RawRecord:
    entity: str
    source_id: str
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class SyncPage:
    """One page of records. `next_cursor` is checkpointed after the page; None ends the run."""

    records: Sequence[RawRecord]
    next_cursor: str | None


@runtime_checkable
class Connector(Protocol):
    def describe(self) -> ConnectorDescription: ...

    async def test_connection(self) -> bool: ...

    def backfill(self, cursor: str | None) -> AsyncIterator[SyncPage]: ...

    def incremental(self, cursor: str | None) -> AsyncIterator[SyncPage]: ...

    async def reconcile(self) -> Mapping[str, frozenset[str]]:
        """Source IDs that still exist in the source, per entity."""
        ...

    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]: ...
