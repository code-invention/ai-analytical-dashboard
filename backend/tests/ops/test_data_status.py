import json
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.ops.data_status import data_status
from ops.conftest import SECRET_NAMES, TENANT

pytestmark = pytest.mark.req("REQ-013")


async def _tenant(engine: AsyncEngine) -> dict[str, Any]:
    status = await data_status(engine)
    tenant: dict[str, Any] = next(t for t in status["tenants"] if t["tenant"] == TENANT)
    return tenant


async def test_req013_connector_state_and_last_run_per_job_type(owner_engine: AsyncEngine) -> None:
    tenant = await _tenant(owner_engine)
    moco, notion = tenant["connectors"]
    assert (moco["source"], moco["enabled"], moco["hasCredentials"]) == ("moco", True, True)
    assert (notion["enabled"], notion["hasCredentials"], notion["lastRuns"]) == (False, False, {})
    assert moco["lastRuns"]["backfill"]["status"] == "success"
    assert "error" not in moco["lastRuns"]["backfill"]
    # An older failed backfill is seeded too: only the newest run per job type is reported.
    assert moco["lastRuns"]["backfill"]["endedAt"].startswith("2026-12-01T10:00:00")
    assert moco["lastRuns"]["incremental"]["error"] == "HttpStatusError"
    assert moco["lastRuns"]["incremental"]["endedAt"].startswith("2026-12-02T10:00:00")
    assert moco["rawRecords"] == 1


async def test_req013_job_counts_per_kind_and_state(owner_engine: AsyncEngine) -> None:
    jobs = (await _tenant(owner_engine))["jobs"]
    assert jobs == {
        "sync.incremental": {"queued": 2},
        "sync.backfill": {"failed": 1},
        "other": {"queued": 2},
    }


async def test_req013_table_counts_cover_raw_core_and_curated(owner_engine: AsyncEngine) -> None:
    tables = (await _tenant(owner_engine))["tables"]
    for name in (
        "raw.record",
        "core.person",
        "core.client",
        "core.project",
        "core.document",
        "curated.agg_hours_daily",
    ):
        assert tables[name] == 1, name
    assert tables["core.time_entry"] == 0


@pytest.mark.req("REQ-078")
async def test_req078_output_holds_no_seeded_name_or_error_text(owner_engine: AsyncEngine) -> None:
    out = json.dumps(await data_status(owner_engine))
    for name in SECRET_NAMES:
        assert name not in out
    assert "broke it" not in out
    # A free-text sync_run error is reported as a class "other", not as text.
    tenant = await _tenant(owner_engine)
    assert tenant["connectors"][0]["lastRuns"]["reconcile"]["error"] == "other"
