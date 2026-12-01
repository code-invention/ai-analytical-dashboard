"""Per-source steps around the generic run loop (AIAD-270, REQ-007, REQ-086).

Only MOCO maps into `core` today, so the loop stays source-free: it calls the hooks the source
registered. A hook runs in the same transaction as the page's raw write, so a mapping error
rolls the page back and the run fails with its cursor unchanged.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.moco.mapping import map_deferred_time_entries, map_moco
from aiad.sync.contract import RawRecord
from aiad.sync.queue import enqueue
from aiad.tenancy.worker import run_job

PEOPLE_MATCH = "people.match"
# Sources whose people feed the identity matching (AIAD-139).
MATCH_SOURCES = frozenset({"moco", "jira"})


@dataclass(frozen=True)
class SourceHooks:
    after_page: Callable[[AsyncSession, str, Sequence[RawRecord]], Awaitable[object]] | None = None
    after_run: Callable[[AsyncSession, str], Awaitable[object]] | None = None


HOOKS: Mapping[str, SourceHooks] = {
    "moco": SourceHooks(after_page=map_moco, after_run=map_deferred_time_entries)
}


async def finish_run(engine: AsyncEngine, tenant_id: str, source: str) -> None:
    """After a successful run: map what pages deferred, then queue one `people.match`."""
    hooks = HOOKS.get(source, SourceHooks())
    after_run = hooks.after_run
    if after_run is not None:
        await run_job(engine, tenant_id, lambda s: after_run(s, tenant_id))
    if source in MATCH_SOURCES:

        async def queue_match(session: AsyncSession) -> None:
            await enqueue(
                session, tenant_id, PEOPLE_MATCH, "high", dedupe_key=f"{PEOPLE_MATCH}:{tenant_id}"
            )

        await run_job(engine, tenant_id, queue_match)
