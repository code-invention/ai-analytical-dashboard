"""Prebuilt dashboards shipped as spec JSON and loaded by `aiad seed-dashboards` (AIAD-184)
and created by the `dashboards.seed` job (AIAD-377).

Each connected app has a dashboard of its own, created by the `dashboards.seed_app` job after
the first successful sync of that app (AIAD-535).

The owner is a system user without roles, so nobody edits the dashboard. Every Management user
of the tenant gets a view-only share. A new one gets it at the first sign-in (AIAD-386).
"""

import json
from collections.abc import Mapping
from importlib import resources
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.dashboards.spec import WidgetSpec

SYSTEM_OBJECT_ID = "system:prebuilt-dashboards"
# The Management Overview. The Capacity and Delivery dashboard went away on 2026-12-15 (Tech
# Lead): without utilization it showed the widgets of the overview once more (migration 0060).
PREBUILT_COUNT = 1
# The spec file of the dashboard of each app, by the source name of its connector. The title in
# a file is in the title list of `app.ensure_prebuilt_dashboard` (migration 0071).
APP_DASHBOARDS: Mapping[str, str] = {
    "moco": "moco.json",
    "notion": "notion.json",
    "jira": "jira.json",
    "hubspot": "hubspot.json",
    "asana": "asana.json",
}


def _load(file: str) -> tuple[str, list[WidgetSpec]]:
    raw = json.loads(resources.files(__package__).joinpath(file).read_text("utf-8"))
    return raw["title"], [WidgetSpec.model_validate(w) for w in raw["widgets"]]


def load_management_overview() -> tuple[str, list[WidgetSpec]]:
    return _load("management_overview.json")


def load_app_dashboard(source: str) -> tuple[str, list[WidgetSpec]]:
    return _load(APP_DASHBOARDS[source])


def place_widgets(widgets: list[WidgetSpec]) -> list[dict[str, Any]]:
    """Pack the widgets left to right, wrapping at the 12 columns of the grid."""
    placed: list[dict[str, Any]] = []
    x = y = row_h = 0
    for widget in widgets:
        w, h = widget.layout.w, widget.layout.h
        if x + w > 12:
            x, y, row_h = 0, y + row_h, 0
        placed.append({"spec": widget.model_dump(mode="json"), "x": x, "y": y})
        x, row_h = x + w, max(row_h, h)
    return placed


_ENSURE = text("SELECT app.ensure_prebuilt_dashboard(:title, CAST(:widgets AS jsonb))")


async def ensure_prebuilt_dashboards(session: AsyncSession) -> list[str]:
    """Create each missing prebuilt dashboard of the session tenant; return the new titles.

    Runs as aiad_worker through the SECURITY DEFINER function (AIAD-377). Never resets.
    """
    title, widgets = load_management_overview()
    return [title] if await _ensure(session, title, widgets) else []


async def ensure_app_dashboard(session: AsyncSession, source: str) -> bool:
    """Create the dashboard of one app for the session tenant; False when it exists.

    Same function and role as `ensure_prebuilt_dashboards`. Never resets.
    """
    return await _ensure(session, *load_app_dashboard(source))


async def _ensure(session: AsyncSession, title: str, widgets: list[WidgetSpec]) -> bool:
    return bool(
        await session.scalar(
            _ENSURE, {"title": title, "widgets": json.dumps(place_widgets(widgets))}
        )
    )


async def seed_management_overview(engine: AsyncEngine, tenant: str) -> int:
    return await _seed(engine, tenant, *load_management_overview())


async def _seed(engine: AsyncEngine, tenant: str, title: str, widgets: list[WidgetSpec]) -> int:
    """Create or reset one prebuilt dashboard for `tenant`; return how many users can view it.

    Runs as aiad_owner (BYPASSRLS): every statement names the tenant. Repeatable.
    """
    async with engine.begin() as conn:
        if (
            await conn.scalar(text("SELECT 1 FROM app.tenant WHERE tenant_id = :t"), {"t": tenant})
            is None
        ):
            raise LookupError(f"unknown tenant: {tenant}")
        owner = await conn.scalar(
            text(
                "INSERT INTO app.user_account"
                " (tenant_id, entra_object_id, display_name, email, roles)"
                " VALUES (:t, :oid, 'Prebuilt dashboards', 'prebuilt@system.invalid', '{}')"
                " ON CONFLICT (tenant_id, entra_object_id)"
                " DO UPDATE SET display_name = excluded.display_name"
                " RETURNING user_id"
            ),
            {"t": tenant, "oid": SYSTEM_OBJECT_ID},
        )
        # The lock of app.ensure_prebuilt_dashboard: a reset and the job make no second copy.
        await conn.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtext('prebuilt-dashboard:' || :t || ':' || :title))"
            ),
            {"t": tenant, "title": title},
        )
        # Replace the old copy so the spec in the repository is the one shown.
        await conn.execute(
            text(
                "DELETE FROM app.dashboard"
                " WHERE tenant_id = :t AND owner_id = :o AND title = :title"
            ),
            {"t": tenant, "o": owner, "title": title},
        )
        dashboard = await conn.scalar(
            text(
                "INSERT INTO app.dashboard (tenant_id, owner_id, title) VALUES (:t, :o, :title)"
                " RETURNING id"
            ),
            {"t": tenant, "o": owner, "title": title},
        )
        for placed in place_widgets(widgets):
            await conn.execute(
                text(
                    "INSERT INTO app.widget (tenant_id, dashboard_id, spec, x, y)"
                    " VALUES (:t, :d, CAST(:spec AS jsonb), :x, :y)"
                ),
                {
                    "t": tenant,
                    "d": dashboard,
                    **placed,
                    "spec": json.dumps(placed["spec"]),
                },
            )
        shared = await conn.execute(
            text(
                "INSERT INTO app.dashboard_share (tenant_id, dashboard_id, owner_id, user_id)"
                " SELECT :t, :d, :o, user_id FROM app.user_account"
                " WHERE tenant_id = :t AND 'management' = ANY(roles)"
            ),
            {"t": tenant, "d": dashboard, "o": owner},
        )
    return shared.rowcount
