"""Query compiler: allowlists, filters and parameterised SQL (REQ-024, REQ-027)."""

import uuid
from datetime import date

import pytest

from aiad.dashboards.spec import WidgetQuery, WidgetSpec
from aiad.metrics.compiler import (
    Compiled,
    CompileError,
    GlobalFilters,
    check_spec,
    compile_query,
)

T = "code-invention"
CLIENT = str(uuid.UUID(int=7))


def _q(**fields: object) -> WidgetQuery:
    return WidgetQuery.model_validate({"metric": "hours", **fields})


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    "fields",
    [
        {"metric": "nope"},
        {"dimensions": ["nope"]},
        {"dimensions": ["person", "team"]},
        {"filters": {"nope": CLIENT}},
        {"filters": {"client": "not-a-uuid"}},
        {"filters": {"client": 5}},
        {"time_range": "last_week"},
        {"time_range": "0000-01"},
        {"time_range": "2026-13"},
        {"time_range": "2026-05/2026-03"},
        {"dimensions": ["person"], "filters": {"client": CLIENT}},
        {"filters": {"client": CLIENT, "person": CLIENT}},
        {"compare_to": "last_week"},
        {"compare_to": "2026-01", "dimensions": ["person"]},
        {"metric": None, "dataset": str(uuid.UUID(int=1))},
    ],
)
def test_req024_unknown_or_unsupported_spec_is_rejected(fields: dict[str, object]) -> None:
    with pytest.raises(CompileError):
        compile_query(_q(**fields), T)


@pytest.mark.req("REQ-024")
@pytest.mark.req("REQ-019")
@pytest.mark.parametrize("metric", ["utilization", "budget_burn", "revenue", "project_margin"])
def test_req024_deferred_metric_is_rejected(metric: str) -> None:
    with pytest.raises(CompileError, match="deferred"):
        compile_query(_q(metric=metric), T)


@pytest.mark.req("REQ-024")
def test_req024_a_grouped_only_metric_is_rejected_without_its_dimension() -> None:
    # project_overview has no total: a source project can link to two AIAD projects.
    with pytest.raises(CompileError, match="metric project_overview needs the dimension project"):
        compile_query(_q(metric="project_overview"), T)
    compiled = compile_query(_q(metric="project_overview", dimensions=["project"]), T)
    assert "curated.v_project_360" in compiled.sql


@pytest.mark.req("REQ-024")
def test_req024_values_are_bind_parameters_and_sql_holds_only_allowlisted_text() -> None:
    compiled = compile_query(
        _q(dimensions=["client"], filters={"client": [CLIENT]}, time_range="2026-01/2026-03"), T
    )
    assert CLIENT not in compiled.sql
    assert T not in compiled.sql
    assert compiled.params["tenant_id"] == T
    assert compiled.params["ids0"] == [CLIENT]
    assert "GROUP BY dimension_id" in compiled.sql
    assert compiled.columns == [
        {"name": "client", "type": "string"},
        {"name": "hours", "type": "number"},
    ]


@pytest.mark.req("REQ-024")
def test_req024_hours_is_the_total_of_all_logged_hours_with_no_billable_part() -> None:
    compiled = compile_query(_q(), T)
    assert [c["name"] for c in compiled.columns] == ["hours"]
    assert "sum(booked_hours)" in compiled.sql
    assert "billable" not in compiled.sql
    assert compiled.row_key is False


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize("dimension", ["person", "team", "client", "project"])
def test_req024_a_grouped_row_starts_with_the_name_and_ends_with_the_id(dimension: str) -> None:
    compiled = compile_query(_q(dimensions=[dimension]), T)
    assert compiled.row_key is True
    assert compiled.columns[0] == {"name": dimension, "type": "string"}
    select = compiled.sql.split(" FROM ")[0]
    assert select.startswith("SELECT COALESCE(max(dimension_name), CAST(dimension_id AS text),")
    assert f"'No {dimension}'" in select
    assert select.endswith(", dimension_id")
    assert compiled.sql.endswith("GROUP BY dimension_id ORDER BY 1, dimension_id")


@pytest.mark.req("REQ-024")
def test_req024_billable_ratio_is_recomputed_from_sums_not_averaged() -> None:
    sql = compile_query(_q(metric="billable_ratio", dimensions=["person"]), T).sql
    assert "sum(billable_hours) / NULLIF(sum(booked_hours), 0)" in sql
    assert "avg(" not in sql


@pytest.mark.req("REQ-027")
def test_req027_date_and_client_filters_apply_on_the_client_dimension() -> None:
    filters = GlobalFilters(date(2026, 2, 15), date(2026, 4, 10), (uuid.UUID(CLIENT),))
    compiled = compile_query(_q(dimensions=["client"]), T, filters)
    # The filter counts the selected days, not the whole months around them.
    assert compiled.params["date_from"] == date(2026, 2, 15)
    assert compiled.params["date_to"] == date(2026, 4, 10)
    assert "day >= :date_from AND day <= :date_to" in compiled.sql
    assert "curated.v_hours_daily" in compiled.sql
    assert compiled.params["ids0"] == [CLIENT]
    assert compiled.notes == []


@pytest.mark.req("REQ-027")
def test_req027_a_time_range_covers_its_last_month_to_the_last_day() -> None:
    compiled = compile_query(_q(time_range="2026-01/2026-02"), T)
    assert (compiled.params["range_from"], compiled.params["range_to"]) == (
        date(2026, 1, 1),
        date(2026, 2, 1),
    )
    assert "day >= :range_from" in compiled.sql
    assert "day < (CAST(:range_to AS date) + interval '1 month')" in compiled.sql


@pytest.mark.req("REQ-027")
@pytest.mark.parametrize("dimensions", [["person"], ["team"], ["project"]])
def test_req027_client_filter_without_a_client_dimension_is_flagged(dimensions: list[str]) -> None:
    filters = GlobalFilters(None, None, (uuid.UUID(CLIENT),))
    compiled = compile_query(_q(dimensions=dimensions), T, filters)
    assert compiled.notes == ["filter_not_applicable:client"]
    assert "ids0" not in compiled.params
    assert "dimension_id = ANY" not in compiled.sql


@pytest.mark.req("REQ-027")
def test_req027_reversed_date_range_is_rejected() -> None:
    with pytest.raises(CompileError, match="dateFrom"):
        compile_query(_q(), T, GlobalFilters(date(2026, 3, 1), date(2026, 1, 1)))


@pytest.mark.req("REQ-027")
def test_req027_client_filter_without_a_dimension_sums_that_clients_rows() -> None:
    filters = GlobalFilters(None, None, (uuid.UUID(CLIENT),))
    compiled = compile_query(_q(), T, filters)
    assert compiled.params["dimension"] == "client"
    assert compiled.params["ids0"] == [CLIENT]
    assert compiled.notes == []
    assert "GROUP BY" not in compiled.sql


@pytest.mark.req("REQ-024")
def test_req024_widget_filter_without_a_dimension_is_applied_and_global_client_is_flagged() -> None:
    person = str(uuid.UUID(int=9))
    compiled = compile_query(
        _q(filters={"person": person}), T, GlobalFilters(None, None, (uuid.UUID(CLIENT),))
    )
    assert compiled.params["dimension"] == "person"
    assert compiled.params["ids0"] == [person]
    assert compiled.notes == ["filter_not_applicable:client"]


def _compare(**fields: object) -> tuple[Compiled, Compiled]:
    g = GlobalFilters(client_ids=(uuid.UUID(CLIENT),))
    compiled = compile_query(_q(**fields), T, g, with_compare=True)
    assert compiled.compare is not None
    return compiled, compiled.compare


@pytest.mark.req("REQ-034")
@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"time_range": "2026-03", "compare_to": "previous_period"}, ("2026-02", "2026-02")),
        ({"time_range": "2026-01", "compare_to": "previous_period"}, ("2025-12", "2025-12")),
        (
            {"time_range": "2026-02/2026-04", "compare_to": "previous_period"},
            ("2025-11", "2026-01"),
        ),
        ({"time_range": "2026-03", "compare_to": "previous_year"}, ("2025-03", "2025-03")),
        ({"time_range": "2026-03", "compare_to": "2025-07/2025-08"}, ("2025-07", "2025-08")),
    ],
)
def test_req034_compare_to_compiles_the_comparison_period(
    fields: dict[str, object], expected: tuple[str, str]
) -> None:
    _, compare = _compare(**fields)
    assert (compare.params["range_from"], compare.params["range_to"]) == tuple(
        date(int(x[:4]), int(x[5:]), 1) for x in expected
    )


@pytest.mark.req("REQ-034")
def test_req034_compare_uses_bound_parameters_and_keeps_tenant_and_client_filter() -> None:
    main, compare = _compare(time_range="2026-03", compare_to="previous_period")
    assert compare.params["tenant_id"] == T
    assert compare.params["ids0"] == [CLIENT]
    assert "2026" not in compare.sql and T not in compare.sql
    assert compare.compare is None
    assert main.params["range_from"] == date(2026, 3, 1)


@pytest.mark.req("REQ-034")
def test_req034_compare_of_a_date_filter_is_the_same_number_of_days_before() -> None:
    g = GlobalFilters(date(2026, 4, 10), date(2026, 5, 20))  # 41 days
    compare = compile_query(_q(compare_to="previous_period"), T, g, with_compare=True).compare
    assert compare is not None
    assert (compare.params["date_from"], compare.params["date_to"]) == (
        date(2026, 2, 28),
        date(2026, 4, 9),
    )
    assert "range_from" not in compare.params


@pytest.mark.req("REQ-034")
@pytest.mark.parametrize(
    ("g", "compare_to", "expected"),
    [
        # A whole month compares with the whole month before, not with 31 days.
        (
            GlobalFilters(date(2026, 3, 1), date(2026, 3, 31)),
            "previous_period",
            {"range_from": date(2026, 2, 1), "range_to": date(2026, 2, 1)},
        ),
        (
            GlobalFilters(date(2026, 12, 15), date(2026, 12, 15)),
            "previous_period",
            {"date_from": date(2026, 12, 14), "date_to": date(2026, 12, 14)},
        ),
        (
            GlobalFilters(date(2026, 12, 1), date(2026, 12, 15)),
            "previous_year",
            {"date_from": date(2025, 12, 1), "date_to": date(2025, 12, 15)},
        ),
    ],
)
def test_req034_compare_keeps_whole_months_and_shifts_other_periods_by_days(
    g: GlobalFilters, compare_to: str, expected: dict[str, date]
) -> None:
    compare = compile_query(_q(compare_to=compare_to), T, g, with_compare=True).compare
    assert compare is not None
    periods = {k: v for k, v in compare.params.items() if k.startswith(("range_", "date_"))}
    assert periods == expected


@pytest.mark.req("REQ-034")
def test_req034_previous_year_of_a_leap_day_is_the_28th() -> None:
    g = GlobalFilters(date(2028, 2, 20), date(2028, 2, 29))
    compare = compile_query(_q(compare_to="previous_year"), T, g, with_compare=True).compare
    assert compare is not None
    # 20 to 29 February 2028 is not a whole month, so the days shift by one year.
    assert (compare.params["date_from"], compare.params["date_to"]) == (
        date(2027, 2, 20),
        date(2027, 2, 28),
    )


@pytest.mark.req("REQ-034")
def test_req034_query_without_compare_to_has_no_comparison() -> None:
    assert compile_query(_q(time_range="2026-03"), T).compare is None


@pytest.mark.req("REQ-034")
@pytest.mark.parametrize(
    "g",
    [
        GlobalFilters(),
        GlobalFilters(date_from=date(2026, 1, 1)),
        GlobalFilters(date_to=date(2026, 1, 9)),
    ],
)
def test_req034_relative_compare_without_a_period_gives_no_comparison_and_a_note(
    g: GlobalFilters,
) -> None:
    compiled = compile_query(_q(compare_to="previous_period"), T, g, with_compare=True)
    assert compiled.compare is None
    assert "compare_needs_date_range" in compiled.notes


@pytest.mark.req("REQ-034")
def test_req034_current_period_is_the_overlap_of_time_range_and_date_filter() -> None:
    g = GlobalFilters(date_from=date(2026, 3, 15), date_to=date(2026, 9, 1))
    fields = {"time_range": "2026-01/2026-04", "compare_to": "previous_period"}
    compare = compile_query(_q(**fields), T, g, with_compare=True).compare
    assert compare is not None  # overlap is 15 March to 30 April, 47 days
    assert (compare.params["date_from"], compare.params["date_to"]) == (
        date(2026, 1, 27),
        date(2026, 3, 14),
    )
    apart = GlobalFilters(date_from=date(2026, 8, 1), date_to=date(2026, 9, 1))
    assert compile_query(_q(**fields), T, apart, with_compare=True).compare is None


@pytest.mark.req("REQ-034")
def test_req034_compare_is_not_built_unless_asked_and_a_dimension_is_still_rejected() -> None:
    fields = {"time_range": "2026-03", "compare_to": "previous_period"}
    assert compile_query(_q(**fields), T).compare is None
    with pytest.raises(CompileError):
        compile_query(_q(dimensions=["person"], **fields), T)


@pytest.mark.req("REQ-034")
def test_req034_snapshot_metric_drops_compare_to_with_a_note_instead_of_an_error() -> None:
    query = WidgetQuery.model_validate({"metric": "pipeline", "compare_to": "previous_period"})
    compiled = compile_query(query, T, with_compare=True)
    assert compiled.compare is None
    assert "compare_not_supported" in compiled.notes


def _spec(kind: str, query: dict[str, object]) -> WidgetSpec:
    return WidgetSpec.model_validate(
        {"spec_version": 1, "type": kind, "title": "Synthetic", "query": query}
    )


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    ("kind", "query"),
    [
        ("donut", {"metric": "hours", "dimensions": ["team"]}),
        ("bar", {"metric": "billable_ratio", "dimensions": ["team"]}),
        ("area", {"metric": "hours", "dimensions": ["client"]}),
        # The dataset and the SQL of these two are checked where they are known.
        ("donut", {"dataset": "123e4567-e89b-12d3-a456-426614174000"}),
        ("donut", {"ai_query": True}),
    ],
)
def test_req024_a_spec_whose_query_fits_its_type_passes(
    kind: str, query: dict[str, object]
) -> None:
    check_spec(_spec(kind, query))


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    ("kind", "query", "problem"),
    [
        ("bar", {"metric": "happiness"}, "unknown metric happiness"),
        ("donut", {"metric": "hours"}, "a donut needs one dimension"),
        # A ratio of a team is no part of one total.
        (
            "donut",
            {"metric": "billable_ratio", "dimensions": ["team"]},
            "metric billable_ratio has no parts of one total",
        ),
        (
            "donut",
            {"metric": "delivery_health", "dimensions": ["project"]},
            "metric delivery_health has no parts of one total",
        ),
        (
            "donut",
            {"metric": "deals_by_status", "dimensions": ["person"]},
            "metric deals_by_status has no parts of one total",
        ),
        # A task of two projects is in both rows: the rows add up to more than the total.
        (
            "donut",
            {"metric": "open_tasks", "dimensions": ["project"]},
            "metric open_tasks has no parts of one total",
        ),
        (
            "donut",
            {"metric": "overdue_tasks", "dimensions": ["project"]},
            "metric overdue_tasks has no parts of one total",
        ),
        (
            "donut",
            {"metric": "task_status", "dimensions": ["project"]},
            "metric task_status has no parts of one total",
        ),
    ],
)
def test_req024_a_spec_whose_query_does_not_fit_its_type_is_rejected(
    kind: str, query: dict[str, object], problem: str
) -> None:
    with pytest.raises(CompileError, match=problem):
        check_spec(_spec(kind, query))


@pytest.mark.req("REQ-019")
@pytest.mark.req("REQ-024")
def test_req019_a_deal_metric_counts_its_rows_and_groups_by_stage_in_pipeline_order() -> None:
    compiled = compile_query(WidgetQuery(metric="open_deals", dimensions=["stage"]), T)
    assert compiled.sql == (
        "SELECT COALESCE(max(stage_name), CAST(stage_id AS text), 'No stage') AS stage,"
        " count(*) AS open_deals, stage_id, min(stage_position) AS position"
        " FROM curated.v_deal WHERE tenant_id = :tenant_id AND status = 'open'"
        " GROUP BY stage_id ORDER BY min(stage_position), 1, stage_id"
    )
    assert compiled.params == {"tenant_id": T}
    assert (compiled.row_key, compiled.ranked) == (True, True)

    total = compile_query(WidgetQuery(metric="open_deal_value"), T)
    assert total.sql == (
        "SELECT COALESCE(sum(amount), 0) AS open_deal_value FROM curated.v_deal"
        " WHERE tenant_id = :tenant_id AND status = 'open'"
    )
    assert (total.row_key, total.ranked) == (False, False)


@pytest.mark.req("REQ-024")
def test_req024_a_deal_metric_groups_by_stage_or_owner_only_and_an_owner_has_no_rank() -> None:
    by_owner = compile_query(WidgetQuery(metric="deals_by_status", dimensions=["person"]), T)
    assert by_owner.row_key and not by_owner.ranked
    assert "position" not in by_owner.sql
    assert "GROUP BY person_id ORDER BY 1, person_id" in by_owner.sql
    assert (
        "status = 'open'" in by_owner.sql and "WHERE tenant_id = :tenant_id GROUP" in by_owner.sql
    )
    for metric in ("pipeline", "open_deals", "open_deal_value", "deals_by_status"):
        with pytest.raises(CompileError, match=f"metric {metric} takes stage or person only"):
            compile_query(WidgetQuery(metric=metric, dimensions=["client"]), T)
    # The deals of the stages are parts of all deals, so a donut can show them.
    check_spec(_spec("donut", {"metric": "pipeline", "dimensions": ["stage"]}))
