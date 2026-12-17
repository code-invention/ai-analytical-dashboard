"""Map Asana projects (source `asana`) from one page into `core.project` (REQ-098, REQ-016).

Tasks stay in `raw.record`: the issue aggregate and `curated.v_project_risk` read every row of
`core.issue` without a source filter, so an Asana task there would change the Jira figures.
Input passes the connector allowlist again. Upserts are keyed on (tenant, source, source_id) and
leave `client_id` alone, so an Admin link survives a re-import. Counts only in logs.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.connectors.asana.connector import SOURCE
from aiad.connectors.asana.mapping import ALLOWLISTS
from aiad.model.core import Project
from aiad.sync.contract import RawRecord
from aiad.sync.raw_writer import filter_payload

# The status words of MOCO: an archived Asana project is "inactive".
ACTIVE, INACTIVE = "active", "inactive"


def _day(payload: Mapping[str, Any], field: str) -> date | None:
    value = payload.get(field)
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


async def map_asana(session: AsyncSession, tenant_id: str, records: Sequence[RawRecord]) -> int:
    """Upsert the project records of a page; returns the number written. Tasks are skipped."""
    rows: dict[str, dict[str, Any]] = {}
    for record in records:
        allowlist = ALLOWLISTS.get(record.entity)
        if allowlist is None:
            raise ValueError(f"asana does not map entity {record.entity!r}")
        if record.entity != "project":
            continue
        payload = filter_payload(allowlist, dict(record.payload))
        name = payload.get("name")
        if not isinstance(name, str) or not name.strip():
            continue  # name is NOT NULL
        rows[record.source_id] = {
            "tenant_id": tenant_id,
            "source": SOURCE,
            "source_id": record.source_id,
            "name": name.strip(),
            "status": INACTIVE if payload.get("archived") else ACTIVE,
            "start_date": _day(payload, "start_on"),
            "end_date": _day(payload, "due_on"),
        }
    if not rows:
        return 0
    stmt = insert(Project).values(list(rows.values()))
    columns = ("name", "status", "start_date", "end_date")
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["tenant_id", "source", "source_id"],
            set_={c: getattr(stmt.excluded, c) for c in columns},
        )
    )
    return len(rows)
