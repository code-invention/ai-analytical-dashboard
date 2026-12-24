"""Compile a widget query to parameterised SQL on `curated` views (AIAD-147, REQ-024, REQ-027).

Every identifier in the SQL comes from the allowlists below. User values only travel as bind
parameters, never inside the statement text (OWASP A03).
"""

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any

from aiad.dashboards.spec import WidgetQuery, WidgetSpec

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
# One row per day and dimension value, with the name of the value (migration 0059).
_VIEW = "curated.v_hours_daily"
_RATIO = "round(sum(billable_hours) / NULLIF(sum(booked_hours), 0), 4)"
# Period conditions on a day column. The drill-down uses the same ones on the entry date, so
# the records sum to the widget value. `range_to` is the first day of the last month.
PERIOD_CONDITIONS = {
    "range_from": "{day} >= :range_from",
    "range_to": "{day} < (CAST(:range_to AS date) + interval '1 month')",
    "date_from": "{day} >= :date_from",
    "date_to": "{day} <= :date_to",
}


@dataclass(frozen=True)
class Metric:
    columns: tuple[tuple[str, str], ...]  # (output name, aggregate SQL constant)
    sources: tuple[str, ...]
    view: str = _VIEW
    # A snapshot metric shows the state of now: no period and no global filter applies.
    snapshot: bool = False
    # The dimensions a snapshot view can group by. For each one the view has the columns
    # `<name>_id` (a UUID, the key of the row) and `<name>_name`.
    snapshot_dimensions: tuple[str, ...] = ()
    # The values of its rows add up to one total, so a donut can show them. A ratio does not.
    parts: bool = False
    # A constant condition on the rows of a snapshot view, for example the open deals only.
    where: str = ""
    # Snapshot dimensions whose values have a fixed order (the stages of a pipeline): the view
    # has the column `<name>_position`.
    ranked: frozenset[str] = frozenset()
    # The dimensions of a metric with a period. Its view has the shape of `v_hours_daily`: one
    # row per day and dimension value. `total` names the dimension whose rows hold each record
    # once, so a query without a dimension sums these rows.
    dimensions: tuple[str, ...] = DIMENSIONS
    total: str = "project"
    # False: a dashboard shows the metric, and the chat tools do not read it.
    chat: bool = True
    # A snapshot metric that has no total: a query must group by its dimension.
    grouped_only: bool = False


_OPEN = "status = 'open'"


def _deal_metric(*columns: tuple[str, str], where: str = "", parts: bool = True) -> Metric:
    """A HubSpot deal metric on the one-row-per-deal view (migration 0067): the state of now,
    for all deals or grouped by the stage or by the owner (a person)."""
    return Metric(
        columns,
        ("hubspot",),
        "curated.v_deal",
        snapshot=True,
        snapshot_dimensions=("stage", "person"),
        parts=parts,
        where=where,
        ranked=frozenset({"stage"}),
    )


# One row per task and project: a task of two projects counts in each project, and once in a
# total.
_TASKS = "count(DISTINCT work_item_id)"


def _task_metric(*columns: tuple[str, str], where: str = "") -> Metric:
    """An Asana task metric on the view of migration 0069: the state of now, for all tasks or
    for each project.

    The rows of the projects do not add up to the total, because a task of two projects is in
    both rows. So no task metric has parts of one total, and a donut does not take one.
    """
    return Metric(
        columns,
        ("asana",),
        "curated.v_work_item",
        snapshot=True,
        snapshot_dimensions=("project",),
        where=where,
    )


METRICS = {
    # All hours logged, billable or not (Tech Lead, 2026-12-15).
    "hours": Metric((("hours", "COALESCE(sum(booked_hours), 0)"),), ("moco",), parts=True),
    "billable_ratio": Metric((("billable_ratio", _RATIO),), ("moco",)),
    # Days of absence per person or team in the period (migration 0070). An absence has no
    # client and no project. The chat tools do not read absence days (AIAD-534).
    "absence_days": Metric(
        (("absence_days", "COALESCE(sum(absence_days), 0)"),),
        ("moco",),
        "curated.v_absence_daily",
        parts=True,
        dimensions=("person", "team"),
        total="person",
        chat=False,
    ),
    # The projects of TeamOS (source `notion`): the state of now, per client or per status.
    "notion_projects": Metric(
        (("projects", "count(*)"),),
        ("notion",),
        "curated.v_source_project",
        snapshot=True,
        snapshot_dimensions=("client", "status"),
        parts=True,
        where="source = 'notion'",
    ),
    # Deals are counted over all stages, and amounts are summed over all currencies.
    "pipeline": _deal_metric(("deals", "count(*)")),
    "open_deals": _deal_metric(("open_deals", "count(*)"), where=_OPEN),
    "open_deal_value": _deal_metric(("open_deal_value", "COALESCE(sum(amount), 0)"), where=_OPEN),
    "deals_by_status": _deal_metric(
        ("open_deals", f"count(*) FILTER (WHERE {_OPEN})"),
        ("won_deals", "count(*) FILTER (WHERE status = 'won')"),
        ("lost_deals", "count(*) FILTER (WHERE status = 'lost')"),
        ("open_deal_value", f"COALESCE(sum(amount) FILTER (WHERE {_OPEN}), 0)"),
        parts=False,
    ),
    "open_tasks": _task_metric(("open_tasks", _TASKS), where="NOT completed"),
    "overdue_tasks": _task_metric(("overdue_tasks", _TASKS), where="is_overdue"),
    "task_status": _task_metric(
        ("open_tasks", f"{_TASKS} FILTER (WHERE NOT completed)"),
        ("overdue_tasks", f"{_TASKS} FILTER (WHERE is_overdue)"),
        ("completed_tasks", f"{_TASKS} FILTER (WHERE completed)"),
    ),
    # The apps join at the AIAD project (migration 0073): one row per AIAD project, with the
    # sums of its linked MOCO, Jira and Asana projects. A figure is NULL without a link to that
    # app. A source project can link to two AIAD projects, so the rows have no total.
    "project_overview": Metric(
        (
            ("hours_30d", "sum(hours_30d)"),
            ("open_issues", "sum(open_issues)"),
            ("overdue_issues", "sum(overdue_issues)"),
            ("open_tasks", "sum(open_tasks)"),
            ("overdue_tasks", "sum(overdue_tasks)"),
        ),
        ("moco", "jira", "asana"),
        "curated.v_project_360",
        snapshot=True,
        snapshot_dimensions=("project",),
        grouped_only=True,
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
        ("jira",),
        "curated.v_delivery_health",
        snapshot=True,
        snapshot_dimensions=("project",),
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
    # True when the SQL returns one more column after `columns`: the ID of the dimension value.
    # The first column then holds the name, and the ID is the key for filters and the drill-down.
    row_key: bool = False
    # True when the SQL returns one more column after the row key: the position of the row. A
    # result without a sort keeps that order (the stages of a pipeline, not their alphabet).
    ranked: bool = False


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


def _month_end(first: date) -> date:
    index = first.year * 12 + first.month
    return date(index // 12, index % 12 + 1, 1) - timedelta(days=1)


def _year_before(day: date) -> date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return day.replace(year=day.year - 1, day=28)


def _compare_period(query: WidgetQuery, g: GlobalFilters) -> str | tuple[date, date] | None:
    """The comparison period: a `time_range` of whole months, or a first and a last day.

    None when the current period is open.
    """
    assert query.compare_to is not None  # noqa: S101
    if query.dimensions:
        raise CompileError("compare_to takes a query without dimension")
    if _PERIOD.match(query.compare_to):
        return query.compare_to
    if query.compare_to not in ("previous_period", "previous_year"):
        raise CompileError("compare_to must be previous_period, previous_year or YYYY-MM[/YYYY-MM]")
    # The current period is the overlap, in days, of the time range and the date filter.
    starts: list[date] = []
    ends: list[date] = []
    if query.time_range is not None and (cur := _PERIOD.match(query.time_range)):
        starts.append(_month(*cur.group(1, 2)))
        ends.append(_month_end(_month(*cur.group(3, 4)) if cur.group(3) else starts[0]))
    elif not (g.date_from and g.date_to):
        return None
    if g.date_from:
        starts.append(g.date_from)
    if g.date_to:
        ends.append(g.date_to)
    start, end = max(starts), min(ends)
    if start > end:
        return None
    previous_year = query.compare_to == "previous_year"
    if start.day == 1 and end == _month_end(end.replace(day=1)):
        # Whole months compare with whole months: March with February, not with 31 days.
        first, last = start.year * 12 + start.month - 1, end.year * 12 + end.month - 1
        shift = 12 if previous_year else last - first + 1
        return f"{_month_label(first - shift)}/{_month_label(last - shift)}"
    if previous_year:
        return _year_before(start), _year_before(end)
    return start - (end - start) - timedelta(days=1), start - timedelta(days=1)


def _compile_compare(
    query: WidgetQuery, tenant_id: str, g: GlobalFilters, period: str | tuple[date, date]
) -> Compiled:
    # The date filter is the current period, so only the client filter carries over.
    if isinstance(period, str):
        shifted = query.model_copy(update={"time_range": period, "compare_to": None})
        return compile_query(shifted, tenant_id, GlobalFilters(client_ids=g.client_ids))
    shifted = query.model_copy(update={"time_range": None, "compare_to": None})
    return compile_query(shifted, tenant_id, GlobalFilters(*period, g.client_ids))


def _compile_snapshot(
    query: WidgetQuery, metric: Metric, tenant_id: str, g: GlobalFilters
) -> Compiled:
    if query.filters or query.time_range:
        raise CompileError(f"metric {query.metric} takes no filter or time_range")
    if len(query.dimensions) > 1 or (
        query.dimensions and query.dimensions[0] not in metric.snapshot_dimensions
    ):
        allowed = " or ".join(metric.snapshot_dimensions) or "no dimension"
        raise CompileError(f"metric {query.metric} takes {allowed} only")
    if metric.grouped_only and not query.dimensions:
        needed = " or ".join(metric.snapshot_dimensions)
        raise CompileError(f"metric {query.metric} needs the dimension {needed}")
    dimension = query.dimensions[0] if query.dimensions else None
    ranked = dimension in metric.ranked
    notes = [
        f"filter_not_applicable:{n}"
        for n, on in (("date", g.date_from or g.date_to), ("client", g.client_ids))
        if on
    ]
    select = ", ".join(f"{sql} AS {name}" for name, sql in metric.columns)
    columns = [{"name": name, "type": "number"} for name, _ in metric.columns]
    tail = ""
    if dimension is not None:
        # The name first and the ID last, as the row key (the same shape as the hours metrics).
        # A deal without a stage or an owner has no ID: it shows as "No stage" or "No person".
        name = f"COALESCE(max({dimension}_name), CAST({dimension}_id AS text), 'No {dimension}')"
        select = f"{name} AS {dimension}, {select}, {dimension}_id"
        order = "1"
        if ranked:
            select += f", min({dimension}_position) AS position"
            order = f"min({dimension}_position), 1"
        tail = f" GROUP BY {dimension}_id ORDER BY {order}, {dimension}_id"
        columns.insert(0, {"name": dimension, "type": "string"})
    where = "tenant_id = :tenant_id" + (f" AND {metric.where}" if metric.where else "")
    sql = f"SELECT {select} FROM {metric.view} WHERE {where}{tail}"  # noqa: S608
    params = {"tenant_id": tenant_id}
    return Compiled(
        str(query.metric),
        sql,
        params,
        columns,
        notes,
        row_key=dimension is not None,
        ranked=ranked,
    )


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
    if query.ai_query:
        # Its SQL is with the widget row; only the AI-query endpoints run it (as aiad_ai).
        raise CompileError("an AI query does not compile; it has its own endpoint")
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
    only = f"metric {query.metric} takes {' or '.join(metric.dimensions)} only"
    if dimension is not None and dimension not in metric.dimensions:
        raise CompileError(only)
    compare_period = _compare_period(query, g) if query.compare_to is not None else None

    # A widget's own filters are never dropped: they must match the grouping dimension, or
    # (without grouping) name the one dimension whose rows are summed.
    wanted = [(name, _ids(name, value)) for name, value in query.filters.items()]
    for name, _ in wanted:
        if name not in DIMENSIONS:
            raise CompileError(f"unknown filter {name}")
        if name not in metric.dimensions:
            raise CompileError(only)
        if dimension is not None and name != dimension:
            raise CompileError(f"filter {name} needs dimension {name}, not {dimension}")
    if len({name for name, _ in wanted}) > 1:
        raise CompileError("filters on one dimension per query")
    # Without grouping, sum the rows of the filtered dimension; every hours row has a project.
    by_client = bool(g.client_ids) and "client" in metric.dimensions
    source = dimension or (wanted[0][0] if wanted else "client" if by_client else metric.total)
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
    # The date filter applies to the day, so a period of some days counts those days only.
    if g.date_from:
        params["date_from"] = g.date_from
    if g.date_to:
        params["date_to"] = g.date_to
    where += [sql.format(day="day") for key, sql in PERIOD_CONDITIONS.items() if key in params]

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
        # The name is the value that people read; the ID stays last, as the key of the row.
        # Hours of a person in no team have no ID: they show as "No team".
        name = f"COALESCE(max(dimension_name), CAST(dimension_id AS text), 'No {dimension}')"
        select = f"{name} AS {dimension}, {select}, dimension_id"
        tail = " GROUP BY dimension_id ORDER BY 1, dimension_id"
        columns.insert(0, {"name": dimension, "type": "string"})
    sql = f"SELECT {select} FROM {metric.view} WHERE {' AND '.join(where)}{tail}"  # noqa: S608
    compare = None
    if with_compare and query.compare_to is not None:
        if compare_period is None:
            notes.append("compare_needs_date_range")
        else:
            compare = _compile_compare(query, tenant_id, g, compare_period)
    return Compiled(
        query.metric, sql, params, columns, notes, compare, row_key=dimension is not None
    )


def check_spec(spec: WidgetSpec) -> None:
    """Raise CompileError when the metric query of `spec` does not compile or does not fit the
    widget type. A dataset query and an AI query are checked where their data is known."""
    query = spec.query
    if query.metric is None:
        return
    compile_query(query, "")  # no query runs here, so no tenant is necessary
    if spec.type == "donut":
        if len(query.dimensions) != 1:
            raise CompileError("a donut needs one dimension")
        if not METRICS[query.metric].parts:
            raise CompileError(f"metric {query.metric} has no parts of one total; use a bar")
