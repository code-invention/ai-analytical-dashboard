from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from aiad.dashboards.changeset import (
    ChangeSet,
    Current,
    UnknownWidgetError,
    changes_hash,
    plan,
    state_hash,
)

DASHBOARD = "11111111-1111-4111-8111-111111111111"
A = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
B = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def _spec(title: str = "Hours", w: int = 4, h: int = 3, kind: str = "kpi") -> dict[str, Any]:
    return {
        "spec_version": 1,
        "type": kind,
        "title": title,
        "query": {"metric": "hours"},
        "layout": {"w": w, "h": h},
    }


def _changes(*steps: dict[str, Any], **target: Any) -> ChangeSet:
    return ChangeSet.model_validate({**(target or {"dashboard_id": DASHBOARD}), "steps": steps})


def _add(title: str = "Hours", w: int = 4, h: int = 3) -> dict[str, Any]:
    return {"op": "add", "spec": _spec(title, w, h)}


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    "body",
    [
        {"steps": [_add()]},
        {"dashboard_id": DASHBOARD, "new_title": "Team hours", "steps": [_add()]},
        {"dashboard_id": DASHBOARD, "steps": []},
        {"dashboard_id": DASHBOARD, "steps": [_add()] * 13},
        {"new_title": "Team hours", "steps": [{"op": "remove", "widget_id": str(A)}]},
        {
            "dashboard_id": DASHBOARD,
            "steps": [
                {"op": "remove", "widget_id": str(A)},
                {"op": "change", "widget_id": str(A), "spec": _spec()},
            ],
        },
        {
            "dashboard_id": DASHBOARD,
            "steps": [
                {"op": "remove", "widget_id": str(A)},
                {"op": "move", "widget_id": str(A), "x": 0, "y": 0, "w": 4, "h": 3},
            ],
        },
        {
            "dashboard_id": DASHBOARD,
            "steps": [{"op": "move", "widget_id": str(A), "x": 8, "y": 0, "w": 6, "h": 3}],
        },
        {"dashboard_id": DASHBOARD, "steps": [{"op": "add", "spec": {"type": "kpi"}}]},
        {"dashboard_id": DASHBOARD, "steps": [{"op": "delete_dashboard"}]},
    ],
    ids=[
        "no target",
        "two targets",
        "no step",
        "too many steps",
        "new dashboard with a remove step",
        "removed and changed",
        "removed and moved",
        "move outside the grid",
        "invalid widget spec",
        "unknown step",
    ],
)
def test_a_change_set_that_breaks_a_rule_is_rejected(body: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ChangeSet.model_validate(body)


@pytest.mark.req("REQ-042")
def test_a_new_dashboard_fills_rows_of_twelve_columns() -> None:
    changes = _changes(
        _add("One", w=4), _add("Two", w=4, h=5), _add("Three", w=6), new_title="Team hours"
    )

    result = plan([], changes)

    assert [(w.spec["title"], w.x, w.y, w.mark) for w in result.widgets] == [
        ("One", 0, 0, "new"),
        ("Two", 4, 0, "new"),
        ("Three", 0, 5, "new"),  # 4 + 4 + 6 passes 12, so the next row starts below the tallest
    ]
    assert result.removed == []


@pytest.mark.req("REQ-042")
def test_the_plan_marks_each_widget_and_adds_below_the_widgets_that_stay() -> None:
    current = [Current(A, _spec("Old A"), 0, 0), Current(B, _spec("Old B", h=4), 4, 2)]
    changes = _changes(
        {"op": "change", "widget_id": str(A), "spec": _spec("New A", kind="bar")},
        {"op": "move", "widget_id": str(B), "x": 6, "y": 0, "w": 6, "h": 2},
        _add("Added"),
    )

    result = plan(current, changes)

    assert [(w.id, w.spec["title"], w.x, w.y, w.mark) for w in result.widgets] == [
        (A, "New A", 0, 0, "changed"),
        (B, "Old B", 6, 0, "moved"),
        (None, "Added", 0, 3, "new"),
    ]
    assert result.widgets[1].spec["layout"] == {"w": 6, "h": 2}


@pytest.mark.req("REQ-042")
def test_a_removed_widget_leaves_the_plan_and_is_listed() -> None:
    current = [Current(A, _spec("Old A"), 0, 0), Current(B, _spec("Old B"), 4, 0)]

    result = plan(current, _changes({"op": "remove", "widget_id": str(A)}))

    assert [w.id for w in result.widgets] == [B]
    assert result.widgets[0].mark == "unchanged"
    assert result.removed == [current[0]]


@pytest.mark.req("REQ-043")
def test_a_step_on_a_widget_that_is_not_on_the_dashboard_fails() -> None:
    with pytest.raises(UnknownWidgetError):
        plan([Current(B, _spec(), 0, 0)], _changes({"op": "remove", "widget_id": str(A)}))


@pytest.mark.req("REQ-043")
def test_the_hash_follows_the_change_set_and_the_dashboard_state() -> None:
    current = [Current(A, _spec(), 0, 0), Current(B, _spec("Other"), 4, 0)]
    changes = _changes(_add())
    base = state_hash(current)

    assert state_hash(list(reversed(current))) == base
    assert state_hash([Current(A, _spec(), 0, 1), current[1]]) != base
    assert state_hash([Current(A, _spec("Renamed"), 0, 0), current[1]]) != base
    assert changes_hash(changes, base) == changes_hash(_changes(_add()), base)
    assert changes_hash(_changes(_add("Other title")), base) != changes_hash(changes, base)
    assert changes_hash(changes, state_hash([])) != changes_hash(changes, base)


AI_SPEC: dict[str, Any] = {**_spec("Deals by owner", kind="bar"), "query": {"ai_query": True}}
SQL = "SELECT owner_name, count(*) AS deals FROM v_deal GROUP BY owner_name"


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    "step",
    [
        {"op": "add", "spec": AI_SPEC},
        {"op": "add", "spec": _spec(), "sql": SQL},
        {"op": "add", "spec": AI_SPEC, "sql": "  "},
        {"op": "add", "spec": AI_SPEC, "sql": "SELECT 1 -- " + "x" * 10_000},
        {"op": "change", "widget_id": str(A), "spec": AI_SPEC},
        {"op": "remove", "widget_id": str(A), "sql": SQL},
    ],
    ids=[
        "marker without SQL",
        "SQL on a metric widget",
        "blank SQL",
        "SQL too long",
        "change to an AI query without SQL",
        "SQL on a remove step",
    ],
)
def test_the_sql_of_an_ai_query_comes_only_with_its_marker(step: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _changes(step)


@pytest.mark.req("REQ-042")
def test_the_plan_carries_the_sql_and_the_step_of_each_widget() -> None:
    current = [
        Current(A, AI_SPEC, 0, 0, "SELECT 1 AS kept"),
        Current(B, AI_SPEC, 4, 0, "SELECT 1 AS dropped"),
    ]
    changes = _changes(
        {"op": "move", "widget_id": str(A), "x": 0, "y": 3, "w": 6, "h": 3},
        {"op": "change", "widget_id": str(B), "spec": _spec("Hours again")},
        {"op": "add", "spec": AI_SPEC, "sql": SQL},
    )

    result = plan(current, changes)

    assert [(w.mark, w.sql, w.step) for w in result.widgets] == [
        ("moved", "SELECT 1 AS kept", None),
        ("changed", None, 1),  # a metric widget now: the old SQL goes away
        ("new", SQL, 2),
    ]


@pytest.mark.req("REQ-043")
def test_the_state_hash_follows_the_sql_of_a_widget() -> None:
    one = state_hash([Current(A, AI_SPEC, 0, 0, "SELECT 1 AS n")])

    assert state_hash([Current(A, AI_SPEC, 0, 0, "SELECT 2 AS n")]) != one
    assert changes_hash(_changes({"op": "add", "spec": AI_SPEC, "sql": SQL}), one) != changes_hash(
        _changes({"op": "add", "spec": AI_SPEC, "sql": SQL + " LIMIT 5"}), one
    )
