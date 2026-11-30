"""Which MOCO areas a tenant syncs (REQ-086, REQ-003).

The config lives in `app.connector.config` for `source = 'moco'`. Without it, only users,
absences and time entries are on. A bad config raises: the run fails and never reads more.
"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
