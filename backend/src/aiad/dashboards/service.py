"""Dashboards, widgets, layout, view-only shares and copy (AIAD-178, REQ-033, REQ-026, REQ-024).

Row-level security limits every query to the tenant and to dashboards the user owns or that
are shared with the user. The owner checks here turn a visible, not-owned dashboard into a 403.

A widget on an AI query keeps its SQL in `ai_sql`, next to the spec. Only the Apply of an approved
AI proposal passes `sql`; a spec from the browser can keep the SQL of its widget or drop it.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.dashboards.prebuilt import SYSTEM_OBJECT_ID
from aiad.dashboards.spec import WidgetQuery, WidgetSpec
from aiad.metrics.compiler import widget_sources


class NotFoundError(Exception):
    """The dashboard or widget does not exist or the user may not see it."""


class ReadOnlyError(Exception):
    """The user may view the dashboard but not change it."""


class InvalidInputError(Exception):
    """The request is well formed but cannot be applied; nothing was saved."""


NO_AI_QUERY = "A widget on an AI query comes only from an approved AI proposal."
AI_QUERY_TYPE = "A widget on an AI query keeps its type. Ask the AI for a new widget."


@dataclass(frozen=True)
class LayoutItem:
    widget_id: UUID
    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Caller:
    tenant_id: str
    user_id: str


# `prebuilt` marks the seeded dashboard by its owner, never by its title (a user can copy a title).
_ROW = (
    "SELECT d.id, d.title, (d.owner_id::text = :user_id) AS own,"  # noqa: S608
    " EXISTS (SELECT 1 FROM app.user_account o WHERE o.tenant_id = d.tenant_id"
    f" AND o.user_id = d.owner_id AND o.entra_object_id = '{SYSTEM_OBJECT_ID}') AS prebuilt"
    " FROM app.dashboard d WHERE d.tenant_id = :tenant_id"
)
_WIDGETS = text(
    "SELECT id, spec, x, y, created_by, ai_sql FROM app.widget WHERE dashboard_id = :id"
    " ORDER BY y, x, created_at, id"
)


def _sources(spec: Any) -> list[str]:
    # Read-only and derived from the metric catalog; a spec that does not validate has none.
    try:
        return widget_sources(WidgetQuery.model_validate(spec["query"]))
    except (KeyError, TypeError, ValueError):
        return []


def _widget_json(row: Any) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "spec": row.spec,
        "sources": _sources(row.spec),
        "x": row.x,
        "y": row.y,
        "createdBy": row.created_by,
        # The SELECT of a widget on an AI query, for "Show query"; null for every other widget.
        "sql": row.ai_sql,
    }


def _summary(row: Any) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "title": row.title,
        "kind": "own" if row.own else "shared",
        "editable": row.own,
        "prebuilt": row.prebuilt,
    }


async def _find(session: AsyncSession, who: Caller, dashboard_id: UUID) -> Any:
    result = await session.execute(
        text(f"{_ROW} AND d.id = :id"),  # noqa: S608
        {"tenant_id": who.tenant_id, "user_id": who.user_id, "id": dashboard_id},
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError
    return row


async def _owned(
    session: AsyncSession, who: Caller, dashboard_id: UUID, *, lock: bool = False
) -> Any:
    row = await _find(session, who, dashboard_id)
    if not row.own:
        raise ReadOnlyError
    if lock:
        # Every write to the widgets of a dashboard holds its row first, until the
        # transaction ends. A check and the write after it then see the same widgets:
        # no other write lands between them (REQ-043). NO KEY: a new row that only points
        # at the dashboard, such as a share or a proposal, does not wait.
        held = await session.execute(
            text("SELECT 1 FROM app.dashboard WHERE id = :id FOR NO KEY UPDATE"),
            {"id": dashboard_id},
        )
        if held.one_or_none() is None:  # deleted after the read above
            raise NotFoundError
    return row


async def list_dashboards(session: AsyncSession, who: Caller) -> list[dict[str, Any]]:
    result = await session.execute(
        text(f"{_ROW} ORDER BY d.title, d.id"),  # noqa: S608
        {"tenant_id": who.tenant_id, "user_id": who.user_id},
    )
    return [_summary(row) for row in result]


async def get(session: AsyncSession, who: Caller, dashboard_id: UUID) -> dict[str, Any]:
    row = await _find(session, who, dashboard_id)
    widgets = (await session.execute(_WIDGETS, {"id": dashboard_id})).all()
    return {**_summary(row), "widgets": [_widget_json(w) for w in widgets]}


async def own_widgets(
    session: AsyncSession, who: Caller, dashboard_id: UUID
) -> tuple[str, list[Any]]:
    """The title and the widget rows (id, spec, x, y, ai_sql) of a dashboard of the caller."""
    row = await _owned(session, who, dashboard_id)
    widgets = (await session.execute(_WIDGETS, {"id": dashboard_id})).all()
    return row.title, list(widgets)


async def hold(session: AsyncSession, who: Caller, dashboard_id: UUID) -> None:
    """Hold an own dashboard until the transaction ends: no other request writes its
    widgets before then. Call it before a check that a later write depends on."""
    await _owned(session, who, dashboard_id, lock=True)


async def create(session: AsyncSession, who: Caller, title: str) -> dict[str, Any]:
    result = await session.execute(
        text(
            "INSERT INTO app.dashboard (tenant_id, owner_id, title) VALUES (:t, :u, :title)"
            " RETURNING id"
        ),
        {"t": who.tenant_id, "u": who.user_id, "title": title},
    )
    return await get(session, who, result.scalar_one())


async def rename(
    session: AsyncSession, who: Caller, dashboard_id: UUID, title: str
) -> dict[str, Any]:
    await _owned(session, who, dashboard_id)
    await session.execute(
        text("UPDATE app.dashboard SET title = :title, updated_at = now() WHERE id = :id"),
        {"title": title, "id": dashboard_id},
    )
    return await get(session, who, dashboard_id)


async def delete(session: AsyncSession, who: Caller, dashboard_id: UUID) -> None:
    await _owned(session, who, dashboard_id)
    await session.execute(text("DELETE FROM app.dashboard WHERE id = :id"), {"id": dashboard_id})


async def add_widget(
    session: AsyncSession,
    who: Caller,
    dashboard_id: UUID,
    spec: WidgetSpec,
    created_by: str = "user",
    sql: str | None = None,
) -> dict[str, Any]:
    await _owned(session, who, dashboard_id, lock=True)
    if (sql is not None) != (spec.query.ai_query is True):
        raise InvalidInputError(NO_AI_QUERY)
    # A new widget goes below the existing ones in the 12-column grid.
    result = await session.execute(
        text(
            "INSERT INTO app.widget (tenant_id, dashboard_id, spec, x, y, created_by, ai_sql)"
            " SELECT :t, :id, CAST(:spec AS jsonb), 0,"
            " coalesce(max(y + (spec->'layout'->>'h')::int), 0), :by, :sql"
            " FROM app.widget WHERE dashboard_id = :id"
            " RETURNING id, spec, x, y, created_by, ai_sql"
        ),
        {
            "t": who.tenant_id,
            "id": dashboard_id,
            "spec": spec.model_dump_json(),
            "by": created_by,
            "sql": sql,
        },
    )
    return _widget_json(result.one())


async def _owned_widget(session: AsyncSession, who: Caller, widget_id: UUID) -> Any:
    """The widget (its SQL and its type) for a write, with its dashboard held."""
    found = await session.execute(
        text("SELECT dashboard_id FROM app.widget WHERE id = :id"), {"id": widget_id}
    )
    dashboard_id = found.scalar_one_or_none()
    if dashboard_id is None:
        raise NotFoundError
    await _owned(session, who, dashboard_id, lock=True)
    # Read the widget after the lock: a write that held the dashboard can have changed it.
    row = (
        await session.execute(
            text("SELECT ai_sql, spec->>'type' AS kind FROM app.widget WHERE id = :id"),
            {"id": widget_id},
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError
    return row


async def replace_widget(
    session: AsyncSession,
    who: Caller,
    widget_id: UUID,
    spec: WidgetSpec,
    created_by: str | None = None,
    sql: str | None = None,
) -> dict[str, Any]:
    """`sql` is the new SQL of a widget on an AI query. Without it the widget keeps the SQL it
    has; a spec without the marker drops the SQL."""
    row = await _owned_widget(session, who, widget_id)
    marked = spec.query.ai_query is True
    kept = (sql or row.ai_sql) if marked else None
    if (sql is not None and not marked) or (marked and kept is None):
        raise InvalidInputError(NO_AI_QUERY)
    if marked and sql is None and spec.type != row.kind:
        # The kept SQL passed the shape check for its own type only.
        raise InvalidInputError(AI_QUERY_TYPE)
    result = await session.execute(
        text(
            "UPDATE app.widget SET spec = CAST(:spec AS jsonb), updated_at = now(),"
            " created_by = coalesce(:by, created_by), ai_sql = :sql"
            " WHERE id = :id RETURNING id, spec, x, y, created_by, ai_sql"
        ),
        {"spec": spec.model_dump_json(), "id": widget_id, "by": created_by, "sql": kept},
    )
    return _widget_json(result.one())


async def widget_sql(session: AsyncSession, widget_id: UUID) -> str | None:
    """The SQL of a widget on an AI query that the caller can see; None for any other widget."""
    result = await session.execute(
        text("SELECT ai_sql FROM app.widget WHERE id = :id"), {"id": widget_id}
    )
    return result.scalar_one_or_none()


async def delete_widget(session: AsyncSession, who: Caller, widget_id: UUID) -> None:
    await _owned_widget(session, who, widget_id)
    await session.execute(text("DELETE FROM app.widget WHERE id = :id"), {"id": widget_id})


async def save_layout(
    session: AsyncSession, who: Caller, dashboard_id: UUID, items: list[LayoutItem]
) -> None:
    """Move and resize widgets. Width and height live in the spec, so they stay valid."""
    await _owned(session, who, dashboard_id, lock=True)
    ids = [item.widget_id for item in items]
    if len(set(ids)) != len(ids):
        raise InvalidInputError("A widget appears twice in the layout.")
    found = await session.execute(
        text("SELECT id FROM app.widget WHERE dashboard_id = :id AND id = ANY(:ids)"),
        {"id": dashboard_id, "ids": ids},
    )
    if len(found.all()) != len(ids):
        raise InvalidInputError("The layout names a widget that is not on this dashboard.")
    for item in items:
        await session.execute(
            text(
                "UPDATE app.widget SET x = :x, y = :y, updated_at = now(),"
                " spec = jsonb_set(jsonb_set(spec, '{layout,w}', to_jsonb(CAST(:w AS int))),"
                " '{layout,h}', to_jsonb(CAST(:h AS int)))"
                " WHERE id = :id AND dashboard_id = :dashboard"
            ),
            {
                "x": item.x,
                "y": item.y,
                "w": item.w,
                "h": item.h,
                "id": item.widget_id,
                "dashboard": dashboard_id,
            },
        )


async def share(
    session: AsyncSession, who: Caller, dashboard_id: UUID, user_ids: list[UUID]
) -> None:
    """Share view-only with Management users of the same tenant; one bad target fails all."""
    await _owned(session, who, dashboard_id)
    # user_account is under tenant RLS: a user of another tenant is not found here.
    result = await session.execute(
        text(
            "SELECT user_id FROM app.user_account WHERE tenant_id = :t"
            " AND user_id = ANY(:ids) AND 'management' = ANY(roles)"
        ),
        {"t": who.tenant_id, "ids": user_ids},
    )
    valid = {row.user_id for row in result}
    if set(user_ids) - valid or UUID(who.user_id) in user_ids:
        raise InvalidInputError("Share targets must be other Management users of your tenant.")
    for target in user_ids:
        await session.execute(
            text(
                "INSERT INTO app.dashboard_share (tenant_id, dashboard_id, owner_id, user_id)"
                " VALUES (:t, :id, :owner, :target) ON CONFLICT DO NOTHING"
            ),
            {"t": who.tenant_id, "id": dashboard_id, "owner": who.user_id, "target": target},
        )


async def copy(session: AsyncSession, who: Caller, dashboard_id: UUID) -> dict[str, Any]:
    """Copy a visible dashboard and its widgets to a new dashboard of the user; no shares."""
    source = await _find(session, who, dashboard_id)
    created = await create(session, who, f"Copy of {source.title}"[:200])
    new_id = UUID(created["id"])
    await session.execute(
        text(
            "INSERT INTO app.widget (tenant_id, dashboard_id, spec, x, y, ai_sql)"
            " SELECT tenant_id, :new, spec, x, y, ai_sql FROM app.widget WHERE dashboard_id = :old"
        ),
        {"new": new_id, "old": dashboard_id},
    )
    return await get(session, who, new_id)
