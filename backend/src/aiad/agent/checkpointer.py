"""Factory for the LangGraph Postgres checkpointer (REQ-040, REQ-066, ADR-006).

The tables in schema `agent` come from Alembic migration 0024. This module never calls
`setup()`: aiad_app has no CREATE on the schema, and a library upgrade needs a new migration.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row

_CONTEXT_SQL = (
    "SELECT set_config('app.tenant_id', %s, false), set_config('app.user_id', %s, false),"
    " set_config('search_path', 'agent', false)"
)


def thread_id(tenant_id: str, user_id: str, session_id: str) -> str:
    """Build the thread ID that the row-level security policy of the agent tables expects."""
    parts = (tenant_id, user_id, session_id)
    if any(not p or ":" in p for p in parts):
        raise ValueError("tenant, user and session IDs must be non-empty and contain no ':'")
    return ":".join(parts)


@asynccontextmanager
async def open_checkpointer(
    conninfo: str, tenant_id: str, user_id: str
) -> AsyncIterator[AsyncPostgresSaver]:
    """Open one checkpointer for a user; connect as aiad_app, never as the owner.

    The connection carries the tenant and user, so the policy lets it see only the threads that
    start with `<tenant_id>:<user_id>:`. The library uses unqualified table names, so the
    search path is `agent`.
    """
    thread_id(tenant_id, user_id, "x")  # fail fast on an empty or malformed ID
    async with await AsyncConnection.connect(
        conninfo, autocommit=True, prepare_threshold=0, row_factory=dict_row
    ) as conn:
        await conn.execute(_CONTEXT_SQL, (tenant_id, user_id))
        yield AsyncPostgresSaver(conn)
