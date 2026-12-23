"""An Asana import changes no Jira row and no Jira figure (REQ-098, decision D1).

`core.issue`, `curated.agg_issue_daily` and the Jira rows of `curated.v_project_risk` stay as
they are. The view lists every `core.project` row, so an Asana project is one more row with no
issues and no flag, like a MOCO project.
"""

# ruff: noqa: F811

from typing import Any

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.connectors.asana import mapping
from aiad.connectors.asana.core_mapping import map_asana
from aiad.sync.contract import ConnectorDescription, RawRecord
from aiad.sync.raw_writer import write_raw
from aiad.tenancy.worker import run_job
from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_delivery import T, _refresh, _rows, owner, seeded, worker  # noqa: F401

pytestmark = pytest.mark.integration

ISSUES = "SELECT * FROM core.issue WHERE tenant_id = :t ORDER BY source_id"
AGGREGATE = (
    "SELECT tenant_id, day, project_id, open_issues, overdue_issues, open_bugs,"
    " open_bug_age_days_sum, oldest_open_bug_age_days FROM curated.agg_issue_daily"
    " WHERE tenant_id = :t ORDER BY project_id, day"
)
RISK = "SELECT * FROM curated.v_project_risk ORDER BY project_id"
DESCRIPTION = ConnectorDescription("asana", mapping.ALLOWLISTS)


def _figures(engine: Engine) -> dict[str, list[dict[str, Any]]]:
    with engine.connect() as conn:
        issues = [dict(r) for r in conn.execute(text(ISSUES), {"t": T}).mappings()]
        aggregate = [dict(r) for r in conn.execute(text(AGGREGATE), {"t": T}).mappings()]
        risk = _rows(conn, RISK)
    return {"issues": issues, "aggregate": aggregate, "risk": risk}


@pytest.mark.req("REQ-098")
async def test_req098_an_asana_import_leaves_the_jira_rows_and_figures_as_they_were(
    seeded: Engine, worker: AsyncEngine
) -> None:
    await _refresh(worker)
    before = _figures(seeded)
    assert before["issues"] and before["aggregate"]

    projects = [
        RawRecord("project", "1001", mapping.map_project({"name": "Synthetic Asana Project"}))
    ]
    tasks = [
        RawRecord(
            "task",
            f"500{n}",
            mapping.map_task({"gid": f"500{n}", "projects": [{"gid": "1001"}]}, ["1001"]),
        )
        for n in range(5)
    ]

    async def job(session: AsyncSession) -> None:
        await write_raw(session, T, DESCRIPTION, [*projects, *tasks])
        await map_asana(session, T, [*projects, *tasks])

    try:
        await run_job(worker, T, job)
        await _refresh(worker)
        after = _figures(seeded)
        with seeded.connect() as conn:
            work_items = conn.execute(
                text("SELECT count(*) FROM core.work_item WHERE tenant_id = :t"), {"t": T}
            ).scalar_one()
    finally:
        with seeded.begin() as conn:
            for statement in (
                "DELETE FROM raw.record WHERE source = 'asana' AND tenant_id = :t",
                "DELETE FROM core.work_item_project WHERE tenant_id = :t",
                "DELETE FROM core.work_item WHERE tenant_id = :t",
            ):
                conn.execute(text(statement), {"t": T})

    # The tasks are in core, in their own table, and the Jira figures did not move.
    assert work_items == 5

    assert after["issues"] == before["issues"]
    assert after["aggregate"] == before["aggregate"]
    jira_risk = [r for r in after["risk"] if r["project_name"] != "Synthetic Asana Project"]
    assert jira_risk == before["risk"]
    (asana,) = [r for r in after["risk"] if r["project_name"] == "Synthetic Asana Project"]
    assert (asana["open_issues"], asana["overdue_issues"]) == (0, 0)
    assert asana["overdue_flag"] is False
    assert asana["sprint_completion_flag"] is False
