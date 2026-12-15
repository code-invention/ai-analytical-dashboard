"""Daily retention job: audit log and chat sessions (REQ-082, REQ-040, REQ-055).

The job is a system job over all tenants. It calls SECURITY DEFINER functions that select rows
by age only; aiad_worker has no grant on the tables themselves. It logs counts, never content.
"""

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

RETENTION_JOB = "retention.daily"
logger = structlog.get_logger()

_PURGE_AUDIT = text("SELECT app.purge_audit(:days)")
_PURGE_CHAT = text("SELECT app.purge_chat_sessions(:days)")
# Not an age limit: AIAD-384 left the daily call of this function open (10-minute OAuth states).
_PURGE_OAUTH_STATE = text("SELECT app.purge_oauth_state()")

# Replay entries live 24 hours; the function fixes the limit (AIAD-200).
_PURGE_WEBHOOK = text("SELECT app.purge_webhook_delivery()")


async def _call(
    engine: AsyncEngine, name: str, statement: object, params: dict[str, int]
) -> int | None:
    """Run one purge in its own transaction; a failure is logged and gives None."""
    try:
        async with engine.begin() as conn:
            deleted = (await conn.execute(statement, params)).scalar_one()  # type: ignore[call-overload]
    except Exception as error:
        logger.error("retention_failed", step=name, error_type=type(error).__name__)
        return None
    logger.info("retention_done", step=name, deleted=deleted)
    return int(deleted)


async def run_retention(
    engine: AsyncEngine, audit_days: int, chat_days: int
) -> dict[str, int | None]:
    """Delete audit entries, chat sessions (with checkpoints), OAuth states and old webhook IDs.

    The count of a step that failed is None, not 0.
    """
    if audit_days < 1 or chat_days < 1:
        raise ValueError("retention days must be at least 1")
    return {
        "audit": await _call(engine, "audit", _PURGE_AUDIT, {"days": audit_days}),
        "chat": await _call(engine, "chat", _PURGE_CHAT, {"days": chat_days}),
        "oauth_state": await _call(engine, "oauth_state", _PURGE_OAUTH_STATE, {}),
        "webhook_delivery": await _call(engine, "webhook_delivery", _PURGE_WEBHOOK, {}),
    }
