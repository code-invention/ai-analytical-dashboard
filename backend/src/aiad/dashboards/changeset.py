"""A change set: the steps of one AI proposal on one dashboard, and the dashboard they give.

`plan` computes the result without a write. The preview and Apply both use it, so the user
approves exactly the dashboard that Apply saves (REQ-042, REQ-043).
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aiad.agent.sql_guard import MAX_SQL_LENGTH
from aiad.dashboards.spec import WidgetLayout, WidgetSpec

GRID_COLUMNS = 12
MAX_STEPS = 12
# Each widget on an AI query is its own request and its own query when the dashboard opens.
MAX_AI_QUERIES = 6

Mark = Literal["new", "changed", "moved", "unchanged"]


class UnknownWidgetError(ValueError):
    """A step names a widget that is not on the dashboard."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _SpecStep(_Strict):
    """A step that gives a widget its spec. `sql` is the SELECT of a widget on an AI query: the
    spec holds only the marker, and Apply saves the SQL with the widget row."""

    spec: WidgetSpec
    sql: str | None = Field(default=None, min_length=1, max_length=MAX_SQL_LENGTH)

    @model_validator(mode="after")
    def _sql_with_marker(self) -> Self:
        if (self.sql is not None) != (self.spec.query.ai_query is True):
            raise ValueError('set sql exactly when the query of the spec is {"ai_query": true}')
        return self


class AddStep(_SpecStep):
    op: Literal["add"]


class ChangeStep(_SpecStep):
    op: Literal["change"]
    widget_id: UUID


class RemoveStep(_Strict):
    op: Literal["remove"]
    widget_id: UUID


class MoveStep(_Strict):
    op: Literal["move"]
    widget_id: UUID
    x: int = Field(ge=0, le=GRID_COLUMNS - 1)
    y: int = Field(ge=0, le=10_000)
    w: int = Field(ge=1, le=GRID_COLUMNS)
    h: int = Field(ge=1, le=24)

    @model_validator(mode="after")
    def _inside_grid(self) -> Self:
        if self.x + self.w > GRID_COLUMNS:
            raise ValueError(f"x + w must not pass the {GRID_COLUMNS} columns of the grid")
        return self


Step = Annotated[AddStep | ChangeStep | RemoveStep | MoveStep, Field(discriminator="op")]


class ChangeSet(_Strict):
    """The steps on one own dashboard, or on a new dashboard with `new_title`."""

    dashboard_id: UUID | None = None
    new_title: str | None = Field(default=None, min_length=1, max_length=200)
    steps: list[Step] = Field(min_length=1, max_length=MAX_STEPS)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if (self.dashboard_id is None) == (self.new_title is None):
            raise ValueError("set exactly one of dashboard_id or new_title")
        if self.new_title is not None and any(step.op != "add" for step in self.steps):
            raise ValueError("a new dashboard takes only add steps")
        removed = {step.widget_id for step in self.steps if step.op == "remove"}
        seen: set[tuple[str, UUID]] = set()
        for step in self.steps:
            if step.op == "add":
                continue
            # One spec and one place per widget: two steps of a kind would hide the first one.
            kind = "move" if step.op == "move" else "spec"
            if (kind, step.widget_id) in seen:
                raise ValueError(f"widget {step.widget_id} has two steps of the same kind")
            seen.add((kind, step.widget_id))
            if step.op == "move" and step.widget_id in removed:
                raise ValueError(f"widget {step.widget_id} is removed and moved")
        return self


@dataclass(frozen=True)
class Current:
    """A widget as the dashboard holds it now."""

    id: UUID
    spec: dict[str, Any]
    x: int
    y: int
    sql: str | None = None  # the SELECT of a widget on an AI query


@dataclass(frozen=True)
class Planned:
    """A widget of the dashboard after the change set; `id` is None for an added widget."""

    id: UUID | None
    spec: dict[str, Any]
    x: int
    y: int
    mark: Mark
    sql: str | None = None
    # The index of the step that gives the widget its spec; None when the steps keep the spec.
    step: int | None = None


@dataclass(frozen=True)
class Plan:
    widgets: list[Planned]
    removed: list[Current]


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def state_hash(current: Sequence[Current]) -> str:
    """SHA-256 of the widgets of a dashboard; any change after a proposal gives another hash."""
    ordered = sorted(current, key=lambda w: str(w.id))
    rows = [[str(w.id), w.spec, w.x, w.y, w.sql] for w in ordered]
    return hashlib.sha256(_canonical(rows).encode()).hexdigest()


def changes_hash(changes: ChangeSet, base: str) -> str:
    """SHA-256 of the change set and of the dashboard state it was proposed on (REQ-043)."""
    body = {"changes": changes.model_dump(mode="json"), "base": base}
    return hashlib.sha256(_canonical(body).encode()).hexdigest()


def _size(spec: dict[str, Any]) -> tuple[int, int]:
    layout = WidgetLayout.model_validate(spec.get("layout") or {})
    return layout.w, layout.h


def plan(current: Sequence[Current], changes: ChangeSet) -> Plan:
    """The dashboard after the steps. Added widgets fill rows below the widgets that stay."""
    by_id = {w.id: w for w in current}
    for step in changes.steps:
        if step.op != "add" and step.widget_id not in by_id:
            raise UnknownWidgetError(f"widget {step.widget_id} is not on the dashboard")

    removed = {step.widget_id for step in changes.steps if step.op == "remove"}
    changed = {
        step.widget_id: (index, step)
        for index, step in enumerate(changes.steps)
        if step.op == "change"
    }
    moves = {step.widget_id: step for step in changes.steps if step.op == "move"}

    widgets: list[Planned] = []
    for w in current:
        if w.id in removed:
            continue
        spec, sql, x, y = w.spec, w.sql, w.x, w.y
        mark: Mark = "unchanged"
        index: int | None = None
        if (new := changed.get(w.id)) is not None:
            index, mark = new[0], "changed"
            spec, sql = new[1].spec.model_dump(mode="json"), new[1].sql
        if (move := moves.get(w.id)) is not None:
            spec = {**spec, "layout": {"w": move.w, "h": move.h}}
            x, y = move.x, move.y
            mark = "changed" if new is not None else "moved"
        widgets.append(Planned(w.id, spec, x, y, mark, sql, index))

    row_y = max((w.y + _size(w.spec)[1] for w in widgets), default=0)
    row_x = row_height = 0
    for index, step in enumerate(changes.steps):
        if step.op != "add":
            continue
        spec = step.spec.model_dump(mode="json")
        width, height = _size(spec)
        if row_x + width > GRID_COLUMNS:
            row_y, row_x, row_height = row_y + row_height, 0, 0
        widgets.append(Planned(None, spec, row_x, row_y, "new", step.sql, index))
        row_x, row_height = row_x + width, max(row_height, height)

    return Plan(widgets, [w for w in current if w.id in removed])
