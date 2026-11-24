from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.sync.contract import ConnectorDescription, RawRecord
from aiad.sync.raw_writer import UnknownEntityError, WriteCounts, write_raw
from aiad.tenancy.worker import run_job
from sync.conftest import OTHER_TENANT, TENANT
from sync.fake import FakeConnector

pytestmark = pytest.mark.integration

ROWS = "SELECT entity, source_id, payload, synced_at FROM raw.record WHERE source = :s ORDER BY 2"


async def _write(
    engine: AsyncEngine, source: str, *records: RawRecord, tenant: str = TENANT
) -> WriteCounts:
    description = FakeConnector(source).describe()

    async def job(session: AsyncSession) -> WriteCounts:
        return await write_raw(session, tenant, description, records)

    return await run_job(engine, tenant, job)


async def _rows(engine: AsyncEngine, source: str, tenant: str = TENANT) -> list[Any]:
    async def job(session: AsyncSession) -> list[Any]:
        return [tuple(r) for r in (await session.execute(text(ROWS), {"s": source})).all()]

    return await run_job(engine, tenant, job)


@pytest.mark.req("REQ-077")
async def test_req077_stored_payload_lacks_fields_outside_allowlist(
    worker_engine: AsyncEngine, source: str
) -> None:
    record = RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": "Open", "iban": "XX00"})
    counts = await _write(worker_engine, source, record)
    assert counts == WriteCounts(written=1, unchanged=0)
    rows = await _rows(worker_engine, source)
    assert rows[0][2] == {"key": "SYN-1", "status": "Open"}


@pytest.mark.req("REQ-001")
@pytest.mark.req("REQ-077")
async def test_req001_req077_entity_not_in_describe_raises_and_writes_nothing(
    worker_engine: AsyncEngine, source: str
) -> None:
    good = RawRecord("issue", "SYN-1", {"key": "SYN-1"})
    bad = RawRecord("absence", "A-1", {"absence_type": "sick"})
    with pytest.raises(UnknownEntityError):
        await _write(worker_engine, source, good, bad)
    assert await _rows(worker_engine, source) == []


@pytest.mark.req("REQ-001")
async def test_req001_empty_source_id_is_rejected(worker_engine: AsyncEngine, source: str) -> None:
    with pytest.raises(ValueError, match="source_id"):
        await _write(worker_engine, source, RawRecord("issue", "", {"key": "x"}))


@pytest.mark.req("REQ-001")
async def test_req001_upsert_skips_unchanged_hash_and_updates_changed(
    worker_engine: AsyncEngine, source: str
) -> None:
    first = RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": "Open"})
    await _write(worker_engine, source, first)
    before = (await _rows(worker_engine, source))[0]

    # A change only in a dropped field does not change the stored payload or the hash.
    same = RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": "Open", "iban": "XX00"})
    assert await _write(worker_engine, source, same) == WriteCounts(written=0, unchanged=1)
    assert (await _rows(worker_engine, source))[0] == before

    changed = RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": "Done"})
    assert await _write(worker_engine, source, changed) == WriteCounts(written=1, unchanged=0)
    after = (await _rows(worker_engine, source))[0]
    assert after[2]["status"] == "Done"
    assert after[3] > before[3]
    assert len(await _rows(worker_engine, source)) == 1


@pytest.mark.req("REQ-001")
async def test_req001_repeated_key_in_one_batch_keeps_the_last_record(
    worker_engine: AsyncEngine, source: str
) -> None:
    records = [RawRecord("issue", "SYN-1", {"key": "SYN-1", "status": s}) for s in ("a", "b")]
    assert await _write(worker_engine, source, *records) == WriteCounts(written=1, unchanged=0)
    assert (await _rows(worker_engine, source))[0][2]["status"] == "b"


@pytest.mark.req("REQ-016")
async def test_req016_write_for_another_tenant_is_rejected_by_rls(
    worker_engine: AsyncEngine, source: str
) -> None:
    async def job(session: AsyncSession) -> WriteCounts:
        description = FakeConnector(source).describe()
        return await write_raw(session, OTHER_TENANT, description, [RawRecord("issue", "1", {})])

    with pytest.raises(DBAPIError, match="row-level security"):
        await run_job(worker_engine, TENANT, job)


@pytest.mark.req("REQ-016")
async def test_req016_tenant_does_not_see_the_other_tenants_raw_rows(
    worker_engine: AsyncEngine, source: str
) -> None:
    await _write(worker_engine, source, RawRecord("issue", "SYN-1", {"key": "SYN-1"}))
    assert await _rows(worker_engine, source, OTHER_TENANT) == []


@pytest.mark.req("REQ-077")
async def test_req077_nested_never_store_field_is_not_stored(
    worker_engine: AsyncEngine, source: str, migrated_url: str
) -> None:
    description = ConnectorDescription(source, {"issue": frozenset({"key", "fields.summary"})})
    payload = {
        "key": "SYN-1",
        "fields": {"summary": "Synthetic", "reporter": {"emailAddress": "a@example.invalid"}},
    }

    async def job(session: AsyncSession) -> WriteCounts:
        return await write_raw(session, TENANT, description, [RawRecord("issue", "SYN-1", payload)])

    await run_job(worker_engine, TENANT, job)
    stored = (await _rows(worker_engine, source))[0][2]
    assert stored == {"key": "SYN-1", "fields": {"summary": "Synthetic"}}
    assert "example.invalid" not in str(stored)
