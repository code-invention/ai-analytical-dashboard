"""The one write path into raw.record (REQ-001, REQ-077).

Every field outside the connector's `describe()` allowlist is dropped before the payload is
hashed or stored. An entity that `describe()` does not list is rejected.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.model.raw import Record
from aiad.sync.contract import ConnectorDescription, RawRecord

_BATCH = 500


class UnknownEntityError(Exception):
    """A record names an entity the connector did not declare in describe()."""


@dataclass(frozen=True)
class WriteCounts:
    written: int
    unchanged: int


def filter_payload(allowlist: frozenset[str], payload: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key in allowlist}


def payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _row(tenant_id: str, description: ConnectorDescription, record: RawRecord) -> dict[str, Any]:
    allowlist = description.entities.get(record.entity)
    if allowlist is None:
        raise UnknownEntityError(f"{description.source} does not declare entity {record.entity!r}")
    if not record.source_id:
        raise ValueError("source_id is required")
    payload = filter_payload(allowlist, dict(record.payload))
    return {
        "tenant_id": tenant_id,
        "source": description.source,
        "entity": record.entity,
        "source_id": record.source_id,
        "payload": payload,
        "payload_hash": payload_hash(payload),
    }


async def write_raw(
    session: AsyncSession,
    tenant_id: str,
    description: ConnectorDescription,
    records: Sequence[RawRecord],
) -> WriteCounts:
    """Upsert by (tenant, source, entity, source_id); a row with the same hash is not touched.

    The session must carry the tenant context; RLS rejects a tenant_id that does not match it.
    All records are checked before the first write, so a bad record writes nothing.
    """
    if not tenant_id:
        raise ValueError("tenant_id is required")
    # Last record wins when a page repeats a key; one statement cannot update a row twice.
    rows = {
        (r["entity"], r["source_id"]): r
        for r in (_row(tenant_id, description, record) for record in records)
    }
    written = 0
    batch = list(rows.values())
    for start in range(0, len(batch), _BATCH):
        stmt = insert(Record).values(batch[start : start + _BATCH])
        upsert = stmt.on_conflict_do_update(
            index_elements=["tenant_id", "source", "entity", "source_id"],
            set_={
                "payload": stmt.excluded.payload,
                "payload_hash": stmt.excluded.payload_hash,
                "synced_at": stmt.excluded.synced_at,
            },
            where=Record.payload_hash != stmt.excluded.payload_hash,
        ).returning(Record.id)
        written += len((await session.execute(upsert)).all())
    return WriteCounts(written=written, unchanged=len(batch) - written)
