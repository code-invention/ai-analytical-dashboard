"""Job `webhook.fetch`: a verified webhook said that a record changed (REQ-014, REQ-015).

The job carries only (source, entity, record ID), all validated by the route. It never writes
payload data. The current state comes from the source through the existing incremental sync:
the handler queues that job under the scheduler's dedupe key, so a burst of webhooks and the
hourly poll share one run. A source without a finished backfill is skipped: the backfill reads
the record anyway.
"""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.sync.queue import Job, enqueue
from aiad.sync.scheduler import INCREMENTAL

KIND = "webhook.fetch"
logger = structlog.get_logger()

# Same gate as the hourly schedule: an enabled, not paused connector with a finished backfill.
# Removing access also pauses (REQ-095). Onboarding needs no check: the 409 guard (AIAD-211)
# stops a tenant that is not live from enabling a connector, so it has none to match.
_READY = text(
    "SELECT EXISTS (SELECT 1 FROM app.connector c WHERE c.source = :s AND c.enabled"
    " AND COALESCE(c.config ->> 'paused', 'false') <> 'true'"
    " AND EXISTS (SELECT 1 FROM app.sync_run r WHERE r.tenant_id = c.tenant_id"
    " AND r.source = c.source AND r.job_type = 'backfill' AND r.status = 'success')"
    " AND NOT EXISTS (SELECT 1 FROM app.sync_cursor k WHERE k.tenant_id = c.tenant_id"
    " AND k.source = c.source AND k.job_type = 'backfill'))"
)


def dedupe_key(source: str, entity: str, record_id: str) -> str:
    return f"{KIND}:{source}:{entity}:{record_id}"


async def handle_fetch(session: AsyncSession, job: Job) -> None:
    source = str(job.payload["source"])
    if not (await session.execute(_READY, {"s": source})).scalar_one():
        logger.info("webhook_fetch_skipped", tenant_id=job.tenant_id, source=source)
        return
    await enqueue(
        session,
        job.tenant_id,
        INCREMENTAL,
        "high",
        payload={"source": source},
        dedupe_key=f"incremental:{source}",
    )
