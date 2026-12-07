"""Append one row to app.audit_event as aiad_app (REQ-055, ADR-003)."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.logging import get_request_id

StepType = Literal["question", "model_call", "tool_call", "sql", "approval", "admin_change"]
Status = Literal["ok", "failed", "stopped"]

MAX_SUMMARY = 2000
# Same shape as the request ID filter in aiad.logging; anything else is stored as NULL.
_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

_SET_CONTEXT = text(
    "SELECT set_config('app.tenant_id', :tenant_id, true),"
    " set_config('app.user_id', :user_id, true)"
)
_INSERT = text(
    "INSERT INTO app.audit_event (tenant_id, user_id, request_id, step_type, tool_name,"
    " input_summary, tokens_in, tokens_out, cost_usd, duration_ms, status)"
    " VALUES (:tenant_id, :user_id, :request_id, :step_type, :tool_name, :input_summary,"
    " :tokens_in, :tokens_out, :cost_usd, :duration_ms, :status)"
)


def safe_request_id(value: str | None) -> str | None:
    return value if value and _REQUEST_ID.fullmatch(value) else None


@dataclass(frozen=True)
class AuditEvent:
    tenant_id: str
    user_id: str
    step_type: StepType
    status: Status
    request_id: str | None = None
    tool_name: str | None = None
    input_summary: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Decimal = Decimal(0)
    duration_ms: int = 0


class AuditWriter:
    """Writes events with the tenant and user of the event as the row-level security context."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def write(self, event: AuditEvent) -> None:
        params = {
            "tenant_id": event.tenant_id,
            "user_id": event.user_id,
            "request_id": safe_request_id(event.request_id or get_request_id()),
            "step_type": event.step_type,
            "tool_name": event.tool_name,
            "input_summary": event.input_summary[:MAX_SUMMARY],
            "tokens_in": event.tokens_in,
            "tokens_out": event.tokens_out,
            "cost_usd": event.cost_usd,
            "duration_ms": event.duration_ms,
            "status": event.status,
        }
        # One transaction per event: the setting is local to it, so a pooled connection keeps
        # no tenant after the commit.
        async with self._engine.begin() as conn:
            await conn.execute(_SET_CONTEXT, params)
            await conn.execute(_INSERT, params)
