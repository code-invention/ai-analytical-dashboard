"""Query compiler: allowlists, filters and parameterised SQL (REQ-024, REQ-027)."""

import uuid
from datetime import date

import pytest

from aiad.dashboards.spec import WidgetQuery
from aiad.metrics.compiler import Compiled, CompileError, GlobalFilters, compile_query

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
def test_req024_values_are_bind_parameters_and_sql_holds_only_allowlisted_text() -> None:
    compiled = compile_query(
        _q(dimensions=["client"], filters={"client": [CLIENT]}, time_range="2026-01/2026-03"), T
    )
    assert CLIENT not in compiled.sql
    assert T not in compiled.sql
    assert compiled.params["tenant_id"] == T
    assert compiled.params["ids0"] == [CLIENT]
    assert "GROUP BY dimension_id" in compiled.sql
    assert [c["name"] for c in compiled.columns] == ["client", "booked_hours", "billable_hours"]


@pytest.mark.req("REQ-024")
def test_req024_billable_ratio_is_recomputed_from_sums_not_averaged() -> None:
    sql = compile_query(_q(metric="billable_ratio", dimensions=["person"]), T).sql
    assert "sum(billable_hours) / NULLIF(sum(booked_hours), 0)" in sql
    assert "avg(" not in sql


@pytest.mark.req("REQ-027")
def test_req027_date_and_client_filters_apply_on_the_client_dimension() -> None:
    filters = GlobalFilters(date(2026, 2, 15), date(2026, 4, 10), (uuid.UUID(CLIENT),))
    compiled = compile_query(_q(dimensions=["client"]), T, filters)
    assert compiled.params["date_from"] == date(2026, 2, 1)
    assert compiled.params["date_to"] == date(2026, 4, 10)
    assert compiled.params["ids0"] == [CLIENT]
    assert compiled.notes == []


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
def test_req034_compare_follows_the_global_date_filter_and_drops_it_for_the_comparison() -> None:
    g = GlobalFilters(date(2026, 4, 10), date(2026, 5, 20))
    compare = compile_query(_q(compare_to="previous_period"), T, g, with_compare=True).compare
    assert compare is not None
    assert (compare.params["range_from"], compare.params["range_to"]) == (
        date(2026, 2, 1),
        date(2026, 3, 1),
    )
    assert "date_from" not in compare.params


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
    assert compare is not None  # overlap is March to April, two months
    assert (compare.params["range_from"], compare.params["range_to"]) == (
        date(2026, 1, 1),
        date(2026, 2, 1),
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
