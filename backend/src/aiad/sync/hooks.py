"""Per-source steps around the generic run loop (AIAD-270, REQ-007, REQ-086).

MOCO, TeamOS, Jira, HubSpot and Asana (projects only) map into `core` today, so the loop stays
source-free: it calls the hooks the source registered. A hook runs in the same transaction as
the page raw write, so a mapping error rolls the page back and the run fails with its cursor
unchanged.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import TextClause
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.asana.core_mapping import map_asana
from aiad.connectors.hubspot.core_mapping import map_deferred_hubspot, map_hubspot
from aiad.connectors.jira.core_mapping import map_deferred_jira_links, map_jira
from aiad.connectors.moco.mapping import map_deferred_time_entries, map_moco
from aiad.connectors.teamos.core_mapping import map_deferred_links, map_teamos
from aiad.model.link_suggestions import KIND as LINK_SUGGEST
from aiad.sync.contract import RawRecord
from aiad.sync.queue import enqueue

PEOPLE_MATCH = "people.match"
AGGREGATE_REFRESH = "aggregate.refresh"
# Sources whose people feed the identity matching (AIAD-139); HubSpot owners since AIAD-289.
MATCH_SOURCES = frozenset({"moco", "jira", "hubspot"})
# Sources whose core rows feed the aggregates (AIAD-152).
REFRESH_SOURCES = frozenset({"moco", "jira"})
# Sources whose clients and projects feed the link suggestions (AIAD-157).
LINK_SOURCES = frozenset({"moco", "jira", "notion", "hubspot", "asana"})


@dataclass(frozen=True)
class SourceHooks:
    after_page: Callable[[AsyncSession, str, Sequence[RawRecord]], Awaitable[object]] | None = None
    after_run: Callable[[AsyncSession, str], Awaitable[object]] | None = None


HOOKS: Mapping[str, SourceHooks] = {
    "moco": SourceHooks(after_page=map_moco, after_run=map_deferred_time_entries),
    "notion": SourceHooks(after_page=map_teamos, after_run=map_deferred_links),
    "jira": SourceHooks(after_page=map_jira, after_run=map_deferred_jira_links),
    "asana": SourceHooks(after_page=map_asana),
    "hubspot": SourceHooks(after_page=map_hubspot, after_run=map_deferred_hubspot),
}


async def finish_run(session: AsyncSession, tenant_id: str, source: str) -> None:
    """In the transaction of the last page: map what pages deferred, then queue the follow-up jobs.

    It shares the transaction with the cursor clear, so a failure here keeps the cursor, fails
    the run and queues nothing.
    """
    after_run = HOOKS.get(source, SourceHooks()).after_run
    if after_run is not None:
        await after_run(session, tenant_id)
    if source in REFRESH_SOURCES:
        await enqueue(
            session,
            tenant_id,
            AGGREGATE_REFRESH,
            "high",
            dedupe_key=f"{AGGREGATE_REFRESH}:{tenant_id}",
        )
    if source in LINK_SOURCES:
        await enqueue(
            session, tenant_id, LINK_SUGGEST, "low", dedupe_key=f"{LINK_SUGGEST}:{tenant_id}"
        )
    if source in MATCH_SOURCES:
        await enqueue(
            session, tenant_id, PEOPLE_MATCH, "high", dedupe_key=f"{PEOPLE_MATCH}:{tenant_id}"
        )


async def close_run(
    session: AsyncSession, tenant_id: str, source: str, clear_cursor: TextClause
) -> None:
    """End a run: clear its cursor and run `finish_run` in one transaction.

    Used for the last page and for a run whose iteration ends without one (AIAD-273).
    """
    await session.execute(clear_cursor, {"t": tenant_id, "s": source})
    await finish_run(session, tenant_id, source)
