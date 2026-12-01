"""Worker container entry point: `python -m aiad.worker` (deploy/compose.yaml)."""

import asyncio
import contextlib
import signal
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.config import Settings, get_settings
from aiad.logging import configure_logging
from aiad.metrics.refresh import handle_refresh
from aiad.model.people_matching import handle_people_match
from aiad.sync.backfill import BACKFILL, make_backfill_handler
from aiad.sync.factories import make_open_connector
from aiad.sync.incremental import make_incremental_handler
from aiad.sync.scheduler import INCREMENTAL, build_scheduler, build_schedules
from aiad.sync.worker import Registry, run_worker
from aiad.tenancy.worker import create_worker_engine

POLL_INTERVAL_SECONDS = 5.0
LEASE = timedelta(minutes=15)


def build_registry(engine: AsyncEngine, settings: Settings) -> Registry:
    """Job handlers by kind; the connector handlers need the engine and the settings."""
    open_connector = make_open_connector(engine, settings)
    return {
        "aggregate.refresh": handle_refresh,
        "people.match": handle_people_match,
        BACKFILL: make_backfill_handler(engine, open_connector),
        INCREMENTAL: make_incremental_handler(engine, open_connector),
    }


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_worker_engine(settings)
    registry = build_registry(engine, settings)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Windows has no loop signal handlers; the container runs Linux.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop.set)
    scheduler = build_scheduler(
        engine, registry, build_schedules(settings.sync_poll_interval_minutes)
    )
    scheduler.start()
    try:
        await run_worker(
            engine,
            registry,
            concurrency=settings.worker_concurrency,
            poll_interval=POLL_INTERVAL_SECONDS,
            lease=LEASE,
            stop=stop,
        )
    finally:
        scheduler.shutdown(wait=False)
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
