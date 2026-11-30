"""Link the people of Entra ID, MOCO and Jira by company email (AIAD-139, REQ-018).

Runs as the `people.match` job after a sync. Every identity of the tenant that has the same
email (case and outer spaces ignored) moves to one `core.person`. An identity with a manual
override never moves, so the override of an Admin survives every later sync. Persons that lose
their last identity give their records to the surviving person. The run is idempotent.
"""

import uuid

import structlog
from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.sync.queue import Job, enqueue

log = structlog.get_logger()
ENTRA = "entra"


def _sql(template: str) -> TextClause:
    """Fill {T} with the session's tenant; RLS checks the same value."""
    return text(template.replace("{T}", "current_setting('app.tenant_id')"))


# One run per tenant at a time: two runs would both merge the same groups.
_LOCK = _sql("SELECT pg_advisory_xact_lock(hashtext('aiad.people.match:' || {T}))")
_ENTRA_USERS = text("SELECT out_object_id, out_name, out_email FROM app.worker_entra_users()")
_HAS_IDENTITY = _sql(
    "SELECT 1 FROM core.person_identity"
    " WHERE tenant_id = {T} AND source = :source AND external_id = :external_id"
)
_SET_EMAIL = _sql(
    "UPDATE core.person_identity SET email = :email"
    " WHERE tenant_id = {T} AND source = :source AND external_id = :external_id"
)
_NEW_PERSON = _sql(
    "INSERT INTO core.person (tenant_id, name, email) VALUES ({T}, :name, :email) RETURNING id"
)
_NEW_IDENTITY = _sql(
    "INSERT INTO core.person_identity (tenant_id, person_id, source, external_id, email)"
    " VALUES ({T}, :person_id, :source, :external_id, :email)"
)
_GROUPS = text(
    "SELECT array_agg(id) AS ids, array_agg(person_id) AS people, array_agg(source) AS sources"
    " FROM core.person_identity"
    " WHERE NOT manual_override AND btrim(COALESCE(email, '')) <> ''"
    " GROUP BY lower(btrim(email)) HAVING count(DISTINCT person_id) > 1"
)
# A manual override that an Admin set while this run was working must not move.
_MOVE = text(
    "UPDATE core.person_identity SET person_id = :target WHERE id = :id AND NOT manual_override"
)
_MOVE_RECORDS = text("SELECT core.move_source_records(:source, :target, :record_source)")
_MERGE = text("SELECT core.merge_orphan_person(:source, :target)")


async def _sync_entra_identities(session: AsyncSession) -> None:
    for user in (await session.execute(_ENTRA_USERS)).all():
        key = {"source": ENTRA, "external_id": user.out_object_id}
        if (await session.execute(_HAS_IDENTITY, key)).first():
            await session.execute(_SET_EMAIL, {**key, "email": user.out_email})
            continue
        person = await session.execute(
            _NEW_PERSON, {"name": user.out_name, "email": user.out_email}
        )
        await session.execute(
            _NEW_IDENTITY, {**key, "person_id": person.scalar_one(), "email": user.out_email}
        )


async def match_people(session: AsyncSession) -> int:
    """Link the identities of the session's tenant; returns how many persons were merged."""
    await session.execute(_LOCK)
    await _sync_entra_identities(session)
    merged = 0
    for group in (await session.execute(_GROUPS)).all():
        target: uuid.UUID = min(group.people)
        orphaned: set[uuid.UUID] = set()
        for ident, person, source in zip(group.ids, group.people, group.sources, strict=True):
            if person == target:
                continue
            moved = await session.execute(_MOVE, {"target": target, "id": ident})
            if moved.rowcount:  # type: ignore[attr-defined]
                # The records of this source follow the identity; the rest stays with the person.
                args = {"source": person, "target": target}
                await session.execute(_MOVE_RECORDS, {**args, "record_source": source})
                orphaned.add(person)
        for person in orphaned:
            await session.execute(_MERGE, {"source": person, "target": target})
            merged += 1
    return merged


async def handle_people_match(session: AsyncSession, job: Job) -> None:
    """Handler for the `people.match` job kind."""
    merged = await match_people(session)
    if merged:
        # Hours are aggregated per person, so the aggregates need a rebuild after a merge.
        await enqueue(
            session,
            job.tenant_id,
            "aggregate.refresh",
            "high",
            dedupe_key="aggregate.refresh:people",
        )
        log.info("people_merged", tenant_id=job.tenant_id, merged=merged)
