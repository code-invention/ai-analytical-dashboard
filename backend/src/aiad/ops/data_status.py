"""Sync and data status per tenant and connector for the deploy summary (REQ-013, REQ-058).

The output goes to GitHub Actions logs, so it holds counts, booleans, states, timestamps and
error classes only: no record, no name, no ID of a source record and no source error text
(REQ-078). The command only reads. It runs as aiad_owner because the per-tenant tables are under
RLS; the owner bypasses RLS, so every query groups by tenant_id explicitly.
"""

import re
from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

# Tables whose row counts show how far the data got: raw, core, curated and the search index.
COUNTED_TABLES = (
    "raw.record",
    "core.person",
    "core.client",
    "core.project",
    "core.time_entry",
    "core.absence",
    "core.issue",
    "core.document",
    "core.document_chunk",
    "curated.agg_hours_daily",
    "curated.agg_capacity_daily",
)
# Job kinds and exception classes are code identifiers; anything else is not reported as text.
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,99}$")
_OTHER = "other"


def _safe(value: str) -> str:
    return value if _IDENTIFIER.match(value) else _OTHER


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _run(status: str, ended_at: datetime | None, error: str | None) -> dict[str, Any]:
    run: dict[str, Any] = {"status": status, "endedAt": _iso(ended_at)}
    if error is not None:
        run["error"] = _safe(error)
    return run


async def data_status(engine: AsyncEngine) -> dict[str, Any]:
    """One entry per tenant; a tenant without connectors or data still appears with zeros."""
    async with engine.connect() as conn:
        tenants = [r[0] for r in await conn.execute(text("SELECT tenant_id FROM app.tenant"))]
        connectors = (
            await conn.execute(
                text(
                    "SELECT c.tenant_id, c.source, c.enabled,"
                    " EXISTS (SELECT 1 FROM app.connector_credential k"
                    "   WHERE k.tenant_id = c.tenant_id AND k.source = c.source) AS has_credentials"
                    " FROM app.connector c ORDER BY c.tenant_id, c.source"
                )
            )
        ).all()
        runs = (
            await conn.execute(
                text(
                    "SELECT DISTINCT ON (tenant_id, source, job_type)"
                    " tenant_id, source, job_type, status, ended_at, error"
                    " FROM app.sync_run ORDER BY tenant_id, source, job_type, started_at DESC"
                )
            )
        ).all()
        jobs = (
            await conn.execute(
                text(
                    "SELECT tenant_id, kind, status, count(*) FROM app.job"
                    " GROUP BY tenant_id, kind, status"
                )
            )
        ).all()
        raw = (
            await conn.execute(
                text("SELECT tenant_id, source, count(*) FROM raw.record GROUP BY 1, 2")
            )
        ).all()
        counts: dict[str, dict[str, int]] = defaultdict(dict)
        for table in COUNTED_TABLES:
            rows = await conn.execute(
                text(f"SELECT tenant_id, count(*) FROM {table} GROUP BY 1")  # noqa: S608
            )
            for tenant, n in rows:
                counts[tenant][table] = n
    last_runs: dict[tuple[str, str], dict[str, Any]] = defaultdict(dict)
    for tenant, source, job_type, status, ended_at, error in runs:
        last_runs[(tenant, source)][job_type] = _run(status, ended_at, error)
    raw_counts = {(tenant, source): n for tenant, source, n in raw}
    job_counts: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(dict))
    for tenant, kind, status, n in jobs:
        bucket = job_counts[tenant][_safe(kind)]
        bucket[status] = bucket.get(status, 0) + n
    return {
        "tenants": [
            {
                "tenant": tenant,
                "connectors": [
                    {
                        "source": _safe(source),
                        "enabled": enabled,
                        "hasCredentials": has_credentials,
                        "rawRecords": raw_counts.get((tenant, source), 0),
                        "lastRuns": last_runs.get((tenant, source), {}),
                    }
                    for t, source, enabled, has_credentials in connectors
                    if t == tenant
                ],
                "jobs": job_counts.get(tenant, {}),
                "tables": {table: counts[tenant].get(table, 0) for table in COUNTED_TABLES},
            }
            for tenant in sorted(tenants)
        ]
    }
