"""The checks on the SQL of a widget on an AI query, without a database (REQ-037)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from aiad.agent.sql_guard import SqlRejectedError
from aiad.dashboards.ai_query import (
    CHART_SHAPE,
    DONUT_SHAPE,
    KPI_SHAPE,
    SENSITIVE,
    _cell,
    check,
    shape_problem,
)


@pytest.mark.req("REQ-037")
def test_req037_a_select_on_the_curated_views_passes() -> None:
    check("SELECT stage, sum(deal_count) AS deals FROM v_pipeline GROUP BY stage")


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("DELETE FROM v_pipeline", "only SELECT"),
        ("SELECT 1; SELECT 2", "exactly one SELECT"),
        ("SELECT * FROM app.user_account", "only schema curated"),
        ("SELECT pg_sleep(1)", "not allowed"),
        ("SELECT name, salary FROM v_people", SENSITIVE),
        ("SELECT not sql at all (", "does not parse"),
    ],
    ids=["a write", "two statements", "another schema", "a function", "a sensitive name", "no SQL"],
)
def test_req037_the_checks_of_the_chat_tool_hold_for_a_widget(sql: str, reason: str) -> None:
    with pytest.raises(SqlRejectedError, match=reason):
        check(sql)


# A first row with an empty cell. The name gives the list its type for the type checker.
ROW_WITH_EMPTY_CELL: list[Any] = ["Won", 3, None]


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize(
    ("kind", "columns", "first", "expected"),
    [
        ("kpi", ["deals"], [Decimal("12.5")], None),
        ("kpi", ["deals"], None, None),  # no row yet: the widget shows its empty state
        ("kpi", ["stage", "deals"], ["Won", 3], KPI_SHAPE),
        ("kpi", ["stage"], ["Won"], KPI_SHAPE),
        ("kpi", ["flag"], [True], KPI_SHAPE),
        ("bar", ["stage", "deals", "amount"], ROW_WITH_EMPTY_CELL, None),
        ("line", ["month", "deals"], [date(2026, 11, 1), 3], None),
        ("bar", ["deals"], [3], CHART_SHAPE),
        ("line", ["month", "stage"], ["2026-11", "Won"], CHART_SHAPE),
        ("area", ["month", "won", "lost"], [date(2026, 11, 1), 3, 1], None),
        ("area", ["deals"], [3], CHART_SHAPE),
        ("donut", ["stage", "deals"], ["Won", 3], None),
        ("donut", ["stage", "deals"], None, None),
        # A ring shows one total: a second number column has no place in it.
        ("donut", ["stage", "deals", "amount"], ["Won", 3, 4], DONUT_SHAPE),
        ("donut", ["stage", "owner"], ["Won", "Synthetic"], DONUT_SHAPE),
        ("donut", ["deals"], [3], DONUT_SHAPE),
        ("table", ["stage", "owner"], ["Won", "Synthetic"], None),
        ("table", [], None, "the query returns no column"),
    ],
)
def test_req042_the_result_must_fit_the_widget_type(
    kind: str, columns: list[str], first: list[Any] | None, expected: str | None
) -> None:
    assert shape_problem(kind, columns, first) == expected


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize(
    ("value", "cell"),
    [
        (None, None),
        (3, 3),
        (Decimal("1.50"), 1.5),
        (Decimal("NaN"), None),
        (float("inf"), None),
        ("Won", "Won"),
        (True, "true"),
        (date(2026, 11, 3), "2026-11-03"),
        (datetime(2026, 11, 3, 8, 30, tzinfo=UTC), "2026-11-03T08:30:00+00:00"),
        (["a", "b"], "['a', 'b']"),
    ],
)
def test_req037_a_database_value_becomes_a_cell_that_json_can_hold(value: Any, cell: Any) -> None:
    assert _cell(value) == cell
