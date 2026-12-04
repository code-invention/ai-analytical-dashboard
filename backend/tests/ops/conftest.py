from collections.abc import AsyncIterator, Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from db.conftest import migrated_url, owner_url  # noqa: F401

TENANT = "ops-status"
# Synthetic names that must never reach the output (REQ-078).
SECRET_NAMES = ("Zora Quillfeather", "Project Nightjar", "Client Mossgrove", "Notes of Ilvane")
CLEANUP = (
    "DELETE FROM curated.agg_hours_daily WHERE tenant_id = :t",
    "DELETE FROM raw.record WHERE tenant_id = :t",
    "DELETE FROM core.document WHERE tenant_id = :t",
    "DELETE FROM core.project WHERE tenant_id = :t",
    "DELETE FROM core.client WHERE tenant_id = :t",
    "DELETE FROM core.person WHERE tenant_id = :t",
    "DELETE FROM app.job WHERE tenant_id = :t",
    "DELETE FROM app.sync_run WHERE tenant_id = :t",
    "DELETE FROM app.connector_credential WHERE tenant_id = :t",
    "DELETE FROM app.connector WHERE tenant_id = :t",
    "DELETE FROM app.tenant WHERE tenant_id = :t",
)
SEED = (
    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
    " VALUES (:t, 'Status Tenant', 'live', true)",
    "INSERT INTO app.connector (tenant_id, source, enabled) VALUES (:t, 'moco', true),"
    " (:t, 'notion', false)",
    "INSERT INTO app.connector_credential (tenant_id, source, ciphertext)"
    " VALUES (:t, 'moco', decode(repeat('ab', 40), 'hex'))",
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at)"
    " VALUES (:t, 'moco', 'backfill', 'success', '2026-12-01T10:00:00+00')",
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, started_at, ended_at, error)"
    " VALUES (:t, 'moco', 'backfill', 'failed', '2026-11-01T09:00:00+00',"
    " '2026-11-01T10:00:00+00', 'OldError')",
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at, error)"
    " VALUES (:t, 'moco', 'incremental', 'failed', '2026-12-02T10:00:00+00', 'HttpStatusError')",
    "INSERT INTO app.sync_run (tenant_id, source, job_type, status, ended_at, error)"
    " VALUES (:t, 'moco', 'reconcile', 'failed', '2026-12-03T10:00:00+00', 'Zora Quillfeather: x')",
    "INSERT INTO app.job (tenant_id, lane, kind, status) VALUES"
    " (:t, 'low', 'sync.incremental', 'queued'), (:t, 'low', 'sync.incremental', 'queued')",
    "INSERT INTO app.job (tenant_id, lane, kind, status, finished_at, last_error) VALUES"
    " (:t, 'low', 'sync.backfill', 'failed', now(), 'Zora Quillfeather broke it')",
    # Two kinds that are not identifiers both count under "other".
    "INSERT INTO app.job (tenant_id, lane, kind, status) VALUES"
    " (:t, 'low', 'odd kind 1', 'queued'), (:t, 'low', 'odd kind 2', 'queued')",
    "INSERT INTO core.person (tenant_id, name) VALUES (:t, 'Zora Quillfeather')",
    "INSERT INTO core.client (tenant_id, source, source_id, name)"
    " VALUES (:t, 'moco', 'c1', 'Client Mossgrove')",
    "INSERT INTO core.project (tenant_id, source, source_id, name)"
    " VALUES (:t, 'moco', 'p1', 'Project Nightjar')",
    "INSERT INTO core.document (tenant_id, source, source_id, title)"
    " VALUES (:t, 'notion', 'd1', 'Notes of Ilvane')",
    "INSERT INTO raw.record (tenant_id, source, source_id, entity, payload, payload_hash)"
    " VALUES (:t, 'moco', 'r1', 'project', '{\"name\": \"Project Nightjar\"}', 'h')",
    "INSERT INTO curated.agg_hours_daily"
    " (tenant_id, day, person_id, project_id, booked_hours, billable_hours)"
    " VALUES (:t, '2026-12-01', gen_random_uuid(), gen_random_uuid(), 8, 6)",
)


@pytest.fixture
def seeded(migrated_url: str) -> Iterator[str]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for statement in CLEANUP + SEED:
            conn.execute(text(statement), {"t": TENANT})
    yield TENANT
    with engine.begin() as conn:
        for statement in CLEANUP:
            conn.execute(text(statement), {"t": TENANT})
    engine.dispose()


@pytest.fixture
async def owner_engine(owner_url: str, seeded: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(owner_url.replace("postgresql://", "postgresql+psycopg://"))
    yield engine
    await engine.dispose()
