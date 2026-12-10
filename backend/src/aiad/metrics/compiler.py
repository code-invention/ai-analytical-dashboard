"""Compile a widget query to parameterised SQL on `curated` views (AIAD-147, REQ-024, REQ-027).

Every identifier in the SQL comes from the allowlists below. User values only travel as bind
parameters, never inside the statement text (OWASP A03).
"""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from aiad.dashboards.spec import WidgetQuery

# Metrics in scope after the MOCO scope decision of 2026-11-30 (REQ-019). The curated views of
# utilization and budget burn stay in the database, but the compiler does not allow them.
DEFERRED = frozenset(
    {
        "utilization",
        "budget_burn",
        "revenue",
        "revenue_forecast",
        "project_margin",
        "unbilled_hours",
    }
)
DIMENSIONS = ("person", "team", "client", "project")
MAX_FILTER_IDS = 100
_VIEW = "curated.v_billable_ratio"
_RATIO = "round(sum(billable_hours) / NULLIF(sum(booked_hours), 0), 4)"


@dataclass(frozen=True)
class Metric:
    columns: tuple[tuple[str, str], ...]  # (output name, aggregate SQL constant)
    definition_key: str | None  # app.metric_definition key; None = no stored definition (draft)
    sources: tuple[str, ...]
    view: str = _VIEW
    # A snapshot metric has one row per tenant: no dimension, period or global filter applies.
    snapshot: bool = False
    # The one dimension a snapshot view can group by (its view has one row per such entity).
    snapshot_dimension: str | None = None


METRICS = {
    "hours": Metric(
        (
            ("booked_hours", "COALESCE(sum(booked_hours), 0)"),
            ("billable_hours", "COALESCE(sum(billable_hours), 0)"),
        ),
        None,
        ("moco",),
    ),
    "billable_ratio": Metric((("billable_ratio", _RATIO),), "billable_ratio", ("moco",)),
    # The views come from migration 0023. Deals are summed over all stages and currencies.
    "pipeline": Metric(
        (("deals", "COALESCE(sum(deal_count), 0)"),),
        "pipeline",
        ("hubspot",),
        "curated.v_pipeline",
        snapshot=True,
    ),
    "delivery_health": Metric(
        (
            (
                "overdue_share",
                "round(sum(overdue_issues)::numeric / NULLIF(sum(open_issues), 0), 4)",
            ),
            (
                "sprint_completion",
                "round(sum(sprint_resolved)::numeric / NULLIF(sum(sprint_issues), 0), 4)",
            ),
            ("open_bugs", "COALESCE(sum(open_bugs), 0)"),
        ),
        "delivery_health",
        ("jira",),
        "curated.v_delivery_health",
        snapshot=True,
        snapshot_dimension="project",
    ),
}


def widget_sources(query: WidgetQuery) -> list[str]:
    """Source names of the query's metric; none for a dataset or an unknown metric."""
    metric = METRICS.get(query.metric) if query.metric else None
    return list(metric.sources) if metric else []


_PERIOD = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])(?:/(\d{4})-(0[1-9]|1[0-2]))?$")


class CompileError(ValueError):
    """The query is not allowed or cannot be compiled; the API answers 422."""


@dataclass(frozen=True)
class GlobalFilters:
    date_from: date | None = None
    date_to: date | None = None
    client_ids: tuple[uuid.UUID, ...] = ()


@dataclass(frozen=True)
class Compiled:
    metric: str
    sql: str
    params: dict[str, Any]
    columns: list[dict[str, str]]
    notes: list[str] = field(default_factory=list)
    # The same metric over the comparison period of a KPI query (REQ-034).
    compare: "Compiled | None" = None
    dataset: str | None = None  # the dataset id of a dataset query; `metric` is empty then


def _ids(name: str, value: Any) -> list[str]:
    values = value if isinstance(value, list) else [value]
    if not values or len(values) > MAX_FILTER_IDS:
        raise CompileError(f"filter {name} needs 1 to {MAX_FILTER_IDS} ids")
    try:
        return [str(uuid.UUID(v)) for v in values]
    except (ValueError, TypeError, AttributeError):
        raise CompileError(f"filter {name} takes UUID values") from None


def _month(year: str, month: str) -> date:
    try:
        return date(int(year), int(month), 1)
    except ValueError:
        raise CompileError("time_range holds an invalid month") from None


def _month_label(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _compare_time_range(query: WidgetQuery, g: GlobalFilters) -> str | None:
    """The `time_range` of the comparison period, or None when the current period is open."""
    assert query.compare_to is not None  # noqa: S101
    if query.dimensions:
        raise CompileError("compare_to takes a query without dimension")
    if _PERIOD.match(query.compare_to):
        return query.compare_to
    if query.compare_to not in ("previous_period", "previous_year"):
        raise CompileError("compare_to must be previous_period, previous_year or YYYY-MM[/YYYY-MM]")
    # The current period is the overlap, in months, of the time range and the date filter.
    starts: list[date] = []
    ends: list[date] = []
    if query.time_range is not None and (cur := _PERIOD.match(query.time_range)):
        starts.append(_month(*cur.group(1, 2)))
        ends.append(_month(*cur.group(3, 4)) if cur.group(3) else starts[0])
    elif not (g.date_from and g.date_to):
        return None
    if g.date_from:
        starts.append(g.date_from.replace(day=1))
    if g.date_to:
        ends.append(g.date_to.replace(day=1))
    start, end = max(starts), min(ends)
    if start > end:
        return None
    first, last = start.year * 12 + start.month - 1, end.year * 12 + end.month - 1
    shift = 12 if query.compare_to == "previous_year" else last - first + 1
    return f"{_month_label(first - shift)}/{_month_label(last - shift)}"


def _compile_compare(
    query: WidgetQuery, tenant_id: str, g: GlobalFilters, time_range: str
) -> Compiled:
    shifted = query.model_copy(update={"time_range": time_range, "compare_to": None})
    # The date filter is the current period, so only the client filter carries over.
    return compile_query(shifted, tenant_id, GlobalFilters(client_ids=g.client_ids))


def _compile_snapshot(
    query: WidgetQuery, metric: Metric, tenant_id: str, g: GlobalFilters
) -> Compiled:
    if query.filters or query.time_range:
        raise CompileError(f"metric {query.metric} takes no filter or time_range")
    if len(query.dimensions) > 1 or (
        query.dimensions and query.dimensions[0] != metric.snapshot_dimension
    ):
        allowed = metric.snapshot_dimension or "no dimension"
        raise CompileError(f"metric {query.metric} takes {allowed} only")
    dimension = metric.snapshot_dimension if query.dimensions else None
    notes = [
        f"filter_not_applicable:{n}"
        for n, on in (("date", g.date_from or g.date_to), ("client", g.client_ids))
        if on
    ]
    select = ", ".join(f"{sql} AS {name}" for name, sql in metric.columns)
    columns = [{"name": name, "type": "number"} for name, _ in metric.columns]
    tail = ""
    if dimension is not None:
        select = f"{dimension}_id, {select}"
        tail = f" GROUP BY {dimension}_id ORDER BY {dimension}_id"
        columns.insert(0, {"name": dimension, "type": "uuid"})
    sql = f"SELECT {select} FROM {metric.view} WHERE tenant_id = :tenant_id{tail}"  # noqa: S608
    return Compiled(str(query.metric), sql, {"tenant_id": tenant_id}, columns, notes)


def _compile_dataset(
    query: WidgetQuery,
    tenant_id: str,
    g: GlobalFilters,
    columns: Sequence[dict[str, str]] | None,
) -> Compiled:
    """All rows of one dataset. Column names are bind parameters. The caller pages the result
    (`table_page`) or adds its own `ORDER BY row_number LIMIT` (the agent tool)."""
    if query.dimensions or query.filters or query.time_range or query.compare_to:
        raise CompileError("a dataset query takes no dimension, filter, time_range or compare_to")
    if columns is None:
        raise CompileError("the dataset columns are missing")
    params: dict[str, Any] = {"tenant_id": tenant_id, "dataset": query.dataset}
    select = []
    for n, column in enumerate(columns):
        params[f"k{n}"] = column["name"]
        select.append(f"data -> CAST(:k{n} AS text) AS c{n}")
    notes = [
        f"filter_not_applicable:{n}"
        for n, on in (("date", g.date_from or g.date_to), ("client", g.client_ids))
        if on
    ]
    sql = (
        f"SELECT {', '.join(select)} FROM curated.v_dataset_rows"  # noqa: S608
        " WHERE tenant_id = :tenant_id AND dataset_id = CAST(:dataset AS uuid)"
    )
    shown = [{"name": c["name"], "type": c["type"]} for c in columns]
    return Compiled("", sql, params, shown, notes, dataset=query.dataset)


def compile_query(
    query: WidgetQuery,
    tenant_id: str,
    global_filters: GlobalFilters | None = None,
    with_compare: bool = False,
    dataset_columns: Sequence[dict[str, str]] | None = None,
) -> Compiled:
    """`dataset_columns` is the mapping of the dataset of a dataset query, read by the caller."""
    g = global_filters or GlobalFilters()
    if query.metric is None:
        return _compile_dataset(query, tenant_id, g, dataset_columns)
    if query.metric in DEFERRED:
        raise CompileError(f"metric {query.metric} is deferred (REQ-019)")
    metric = METRICS.get(query.metric)
    if metric is None:
        raise CompileError(f"unknown metric {query.metric}")
    if g.date_from and g.date_to and g.date_from > g.date_to:
        raise CompileError("dateFrom is after dateTo")
    if metric.snapshot:
        # A snapshot has no time axis: the comparison is dropped with a note, never an error,
        # so one widget cannot fail the whole batch (REQ-034).
        if query.compare_to is None:
            return _compile_snapshot(query, metric, tenant_id, g)
        plain = query.model_copy(update={"compare_to": None})
        snapshot = _compile_snapshot(plain, metric, tenant_id, g)
        return replace(snapshot, notes=[*snapshot.notes, "compare_not_supported"])
    if len(query.dimensions) > 1:
        raise CompileError("one dimension per query")
    dimension = query.dimensions[0] if query.dimensions else None
    if dimension is not None and dimension not in DIMENSIONS:
        raise CompileError(f"unknown dimension {dimension}")
    compare_range = _compare_time_range(query, g) if query.compare_to is not None else None

    # A widget's own filters are never dropped: they must match the grouping dimension, or
    # (without grouping) name the one dimension whose rows are summed.
    wanted = [(name, _ids(name, value)) for name, value in query.filters.items()]
    for name, _ in wanted:
        if name not in DIMENSIONS:
            raise CompileError(f"unknown filter {name}")
        if dimension is not None and name != dimension:
            raise CompileError(f"filter {name} needs dimension {name}, not {dimension}")
    if len({name for name, _ in wanted}) > 1:
        raise CompileError("filters on one dimension per query")
    # Without grouping, sum the rows of the filtered dimension; every hours row has a project.
    source = dimension or (wanted[0][0] if wanted else "client" if g.client_ids else "project")
    params: dict[str, Any] = {"tenant_id": tenant_id, "dimension": source}
    where = ["tenant_id = :tenant_id", "dimension = :dimension"]
    notes: list[str] = []

    if query.time_range is not None:
        match = _PERIOD.match(query.time_range)
        if match is None:
            raise CompileError("time_range must be YYYY-MM or YYYY-MM/YYYY-MM")
        start = _month(*match.group(1, 2))
        end = _month(*match.group(3, 4)) if match.group(3) else start
        if end < start:
            raise CompileError("time_range ends before it starts")
        params["range_from"], params["range_to"] = start, end
        where += ["period_month >= :range_from", "period_month <= :range_to"]
    if g.date_from:
        params["date_from"] = g.date_from.replace(day=1)
        where.append("period_month >= :date_from")
    if g.date_to:
        params["date_to"] = g.date_to
        where.append("period_month <= :date_to")

    # The global client filter applies when the rows are client rows (REQ-027); else it is flagged.
    wanted += [("client", [str(i) for i in g.client_ids])] if g.client_ids else []
    for n, (name, ids) in enumerate(wanted):
        if name == source:
            params[f"ids{n}"] = ids
            where.append(f"dimension_id = ANY(CAST(:ids{n} AS uuid[]))")
        else:
            notes.append(f"filter_not_applicable:{name}")

    select = ", ".join(f"{sql} AS {name}" for name, sql in metric.columns)
    columns = [{"name": name, "type": "number"} for name, _ in metric.columns]
    tail = ""
    if dimension is not None:
        select = f"dimension_id, {select}"
        tail = " GROUP BY dimension_id ORDER BY dimension_id"
        columns.insert(0, {"name": dimension, "type": "uuid"})
    sql = f"SELECT {select} FROM {_VIEW} WHERE {' AND '.join(where)}{tail}"  # noqa: S608
    compare = None
    if with_compare and query.compare_to is not None:
        if compare_range is None:
            notes.append("compare_needs_date_range")
        else:
            compare = _compile_compare(query, tenant_id, g, compare_range)
    return Compiled(query.metric, sql, params, columns, notes, compare)
