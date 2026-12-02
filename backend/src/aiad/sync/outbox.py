"""Transactional outbox (PRD A.1, ADR-007): publish in the data transaction, dispatch to jobs.

`publish` writes the event envelope in the caller's transaction, so a rolled-back data change
leaves no event. The dispatcher works one tenant at a time; it enqueues the follow-up jobs and
marks the events dispatched in one transaction, so a crash loses neither. A job carries ids
only, never record content (REQ-077).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, cast

import structlog
from sqlalchemy import CursorResult, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.queue import Lane, enqueue
from aiad.tenancy.worker import run_job

logger = structlog.get_logger()
Action = Literal["created", "updated", "deleted"]
SCHEMA_VERSION = 1
BATCH = 100

_PUBLISH = text(
    "INSERT INTO app.outbox_event"
    " (tenant_id, event_id, source, entity, entity_id, action, occurred_at, schema_version)"
    " VALUES (:tenant_id, :event_id, :source, :entity, :entity_id, :action, :occurred_at,"
    " :schema_version) ON CONFLICT (tenant_id, event_id) DO NOTHING"
)
_PENDING = text(
    "SELECT id, event_id, source, entity, entity_id, action FROM app.outbox_event"
    " WHERE dispatched_at IS NULL ORDER BY created_at, id LIMIT :batch FOR UPDATE SKIP LOCKED"
)
_MARK = text("UPDATE app.outbox_event SET dispatched_at = now() WHERE id = ANY(:ids)")
_TENANTS = text("SELECT app.worker_tenants()")


@dataclass(frozen=True)
class Event:
    """The standard envelope (PRD A.1). `event_id` makes duplicates harmless."""

    event_id: uuid.UUID
    tenant_id: str
    source: str
    entity: str
    entity_id: str
    action: Action
    occurred_at: datetime
    schema_version: int = SCHEMA_VERSION


@dataclass(frozen=True)
class Route:
    """A job kind for events that match; `None` for sources or entities matches all."""

    kind: str
    lane: Lane
    sources: frozenset[str] | None = None
    entities: frozenset[str] | None = None

    def matches(self, source: str, entity: str) -> bool:
        return (self.sources is None or source in self.sources) and (
            self.entities is None or entity in self.entities
        )


# people.match and aggregate.refresh are queued at the end of a run (sync/hooks.py);
# link.suggest adds its route with its handler (AIAD-157).
ROUTES = (
    Route("index.update", "high", sources=frozenset({"notion"}), entities=frozenset({"document"})),
)


async def publish(session: AsyncSession, event: Event) -> bool:
    """Insert the event in the caller's transaction; False when the event_id is known.

    The session must carry the event's tenant context (RLS checks the tenant match).
    """
    result = await session.execute(
        _PUBLISH,
        {
            "tenant_id": event.tenant_id,
            "event_id": event.event_id,
            "source": event.source,
            "entity": event.entity,
            "entity_id": event.entity_id,
            "action": event.action,
            "occurred_at": event.occurred_at,
            "schema_version": event.schema_version,
        },
    )
    return cast("CursorResult[Any]", result).rowcount == 1


async def _dispatch_tenant(
    session: AsyncSession, tenant: str, routes: Sequence[Route], batch: int
) -> int:
    events = (await session.execute(_PENDING, {"batch": batch})).mappings().all()
    for event in events:
        payload = {
            key: str(event[key]) for key in ("event_id", "source", "entity", "entity_id", "action")
        }
        for route in routes:
            if not route.matches(event["source"], event["entity"]):
                continue
            await enqueue(
                session,
                tenant,
                route.kind,
                route.lane,
                payload=payload,
                dedupe_key=f"{route.kind}:{event['event_id']}",
            )
    if events:
        await session.execute(_MARK, {"ids": [event["id"] for event in events]})
    return len(events)


async def dispatch(
    engine: AsyncEngine, routes: Sequence[Route] = ROUTES, batch: int = BATCH
) -> int:
    """Turn pending events of every tenant into jobs; returns how many events were dispatched.

    One failing tenant is logged and the others still run.
    """
    async with engine.connect() as conn:
        tenants = [row[0] for row in await conn.execute(_TENANTS)]
    total = 0
    for tenant in tenants:

        async def job(session: AsyncSession, tenant: str = tenant) -> int:
            return await _dispatch_tenant(session, tenant, routes, batch)

        try:
            total += await run_job(engine, tenant, job)
        except Exception as error:
            logger.error("outbox_tenant_failed", tenant_id=tenant, error_type=type(error).__name__)
    return total
