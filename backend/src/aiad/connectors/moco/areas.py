"""Which MOCO areas a tenant syncs (REQ-086, REQ-003).

The config lives in `app.connector.config` for `source = 'moco'`. Without it, only users,
absences and time entries are on. A bad config raises: the run fails and never reads more.
"""

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from aiad.model.sync import Connector

AREAS: Mapping[str, frozenset[str]] = {
    "users": frozenset({"user"}),
    "absences": frozenset({"absence"}),
    "time_entries": frozenset({"time_entry"}),
    "employments": frozenset({"employment"}),
    "clients": frozenset({"customer"}),
    "projects": frozenset({"project", "task", "budget"}),
    "invoices": frozenset({"invoice"}),
    "planned_billing": frozenset({"planned_billing"}),
    "cost_rates": frozenset({"cost_rate"}),
}
DEFAULT_ON = frozenset({"users", "absences", "time_entries"})
ALL_ENTITIES = frozenset().union(*AREAS.values())
DEFAULT_ENTITIES = frozenset().union(*(AREAS[a] for a in DEFAULT_ON))


def parse_areas(config: Any) -> frozenset[str]:
    """Entities that are on for a connector config; ValueError on an unknown or non-bool area."""
    if config is None:
        config = {}
    if not isinstance(config, Mapping):
        raise ValueError("moco config must be an object")
    areas = config.get("areas", {})
    if not isinstance(areas, Mapping):
        raise ValueError("moco config 'areas' must be an object")
    unknown = sorted(str(name) for name in areas if name not in AREAS)
    if unknown:
        raise ValueError(f"unknown moco areas: {', '.join(unknown)}")
    if any(not isinstance(value, bool) for value in areas.values()):
        raise ValueError("moco area values must be true or false")
    return frozenset().union(
        *(entities for name, entities in AREAS.items() if areas.get(name, name in DEFAULT_ON))
    )


async def load_areas(session: AsyncSession, tenant_id: str) -> frozenset[str]:
    """Read the tenant's config in its own session (RLS); no row means the default."""
    config = await session.scalar(
        select(Connector.config).where(Connector.tenant_id == tenant_id, Connector.source == "moco")
    )
    return parse_areas(config)


def area_states(config: Any) -> dict[str, bool]:
    """Every area with its on/off state, the default applied; ValueError on a bad config."""
    parse_areas(config)
    areas = (config or {}).get("areas", {})
    return {name: bool(areas.get(name, name in DEFAULT_ON)) for name in AREAS}


async def read_area_states(
    conn: AsyncConnection, tenant_id: str, *, lock: bool = False
) -> dict[str, bool]:
    # FOR UPDATE makes a concurrent set wait, so it cannot lose this update.
    query = (
        "SELECT config FROM app.connector WHERE tenant_id = :t AND source = 'moco' FOR UPDATE"
        if lock
        else "SELECT config FROM app.connector WHERE tenant_id = :t AND source = 'moco'"
    )
    config = await conn.scalar(text(query), {"t": tenant_id})
    return area_states(config)


async def write_area_states(
    conn: AsyncConnection, tenant_id: str, changes: Mapping[str, bool]
) -> dict[str, bool]:
    """Store the full areas object for one tenant; other config keys stay. For aiad_owner only."""
    states = {**await read_area_states(conn, tenant_id, lock=True), **changes}
    await conn.execute(
        text(
            "INSERT INTO app.connector (tenant_id, source, config)"
            " VALUES (:t, 'moco', jsonb_build_object('areas', CAST(:areas AS jsonb)))"
            " ON CONFLICT (tenant_id, source) DO UPDATE SET"
            " config = app.connector.config || jsonb_build_object('areas', CAST(:areas AS jsonb)),"
            " updated_at = now()"
        ),
        {"t": tenant_id, "areas": json.dumps(states)},
    )
    return states
