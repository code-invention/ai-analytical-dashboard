"""Map a widget value to the records behind it (AIAD-194, REQ-028).

The widget spec goes through `compile_query` first, so the metric, dimension and filter rules are
the ones of `POST /api/query`. The filters of the compiled query then apply to one allowlisted
record view (`curated.v_drill_*`), so the records sum to the KPI value with the same filters.
View and column names come from the tables below; user values only travel as bind parameters.
A time entry shows names (person, team, project) and no ID: people read the records.

Exception: the records of a task metric are one for each task and project. Without a selected
project, a task of two projects is two records, so a total can have more records than its value.

The records of `project_overview` are the linked apps of the selected AIAD project: one record
for each app, with the names of its linked projects and the figures of that app. They sum to the
figures of the row.
"""

import uuid
from dataclasses import dataclass, field, replace
from typing import Any

from aiad.dashboards.spec import WidgetQuery
from aiad.metrics.compiler import PERIOD_CONDITIONS, CompileError, GlobalFilters, compile_query

MAX_ROWS = 5000


@dataclass(frozen=True)
class Detail:
    view: str
    columns: tuple[tuple[str, str], ...]  # (view column, type)
    order: str
    base_where: str = ""
    # SQL condition per widget dimension; `:value` is the selected value, or ids for a filter.
    dimension_where: dict[str, str] = field(default_factory=dict)
    # The day column that the period of the widget applies to; none for a snapshot view.
    day: str | None = None


_TIME_ENTRY_COLUMNS = (
    ("entry_date", "date"),
    ("person_name", "string"),
    ("team_names", "string"),
    ("project_name", "string"),
    ("hours", "number"),
)
_TIME_ENTRY = Detail(
    "curated.v_drill_time_entry",
    _TIME_ENTRY_COLUMNS,
    "entry_date DESC, person_name, entry_id",
    dimension_where={
        "person": "person_id = ANY(CAST(:ids AS uuid[]))",
        "team": "team_ids && CAST(:ids AS uuid[])",
        "client": "client_id = ANY(CAST(:ids AS uuid[]))",
        "project": "project_id = ANY(CAST(:ids AS uuid[]))",
    },
    day="entry_date",
)
_ISSUE = Detail(
    "curated.v_drill_issue",
    (
        ("issue_id", "uuid"),
        ("issue_key", "string"),
        ("issue_type", "string"),
        ("status", "string"),
        ("created_at", "datetime"),
        ("is_bug", "boolean"),
        ("is_overdue", "boolean"),
        ("project_id", "uuid"),
        ("client_id", "uuid"),
    ),
    "created_at DESC, issue_id",
    base_where="resolved_at IS NULL",
    dimension_where={"project": "project_id = ANY(CAST(:ids AS uuid[]))"},
)
# A deal shows names (stage, owner, company). Its one ID is the client of the company, for the
# Client 360 link.
_DEAL = Detail(
    "curated.v_deal",
    (
        ("deal_name", "string"),
        ("stage_name", "string"),
        ("status", "string"),
        ("amount", "number"),
        ("close_date", "date"),
        ("owner_name", "string"),
        ("company_name", "string"),
        ("client_id", "uuid"),
    ),
    "close_date DESC NULLS LAST, deal_id",
    dimension_where={
        "stage": "stage_id = ANY(CAST(:ids AS uuid[]))",
        "person": "person_id = ANY(CAST(:ids AS uuid[]))",
    },
)
_OPEN_DEAL = replace(_DEAL, base_where="status = 'open'")
# An Asana task has no name in AIAD (REQ-098): a record shows its project, its kind and its dates.
# A task of two projects is one record for each project.
_WORK_ITEM = Detail(
    "curated.v_work_item",
    (
        ("project_name", "string"),
        ("kind", "string"),
        ("due_date", "date"),
        ("is_overdue", "boolean"),
        ("completed", "boolean"),
        ("completed_at", "datetime"),
        ("created_at", "datetime"),
        ("client_id", "uuid"),
    ),
    "due_date NULLS LAST, work_item_id, project_id",
    dimension_where={"project": "project_id = ANY(CAST(:ids AS uuid[]))"},
)
_ABSENCE = Detail(
    "curated.v_absence_day",
    (("day", "date"), ("person_name", "string"), ("team_names", "string")),
    "day DESC, person_name, person_id",
    dimension_where={
        "person": "person_id = ANY(CAST(:ids AS uuid[]))",
        "team": "team_ids && CAST(:ids AS uuid[])",
    },
    day="day",
)
_NOTION_PROJECT = Detail(
    "curated.v_source_project",
    (
        ("project_name", "string"),
        ("status_name", "string"),
        ("client_name", "string"),
        ("start_date", "date"),
        ("client_id", "uuid"),
    ),
    "project_name, project_id",
    base_where="source = 'notion'",
    dimension_where={
        "client": "client_id = ANY(CAST(:ids AS uuid[]))",
        "status": "status_id = ANY(CAST(:ids AS uuid[]))",
    },
)
_PROJECT_LINK = Detail(
    "curated.v_project_360",
    (
        ("source", "string"),
        ("source_project_names", "string"),
        ("hours_30d", "number"),
        ("open_issues", "number"),
        ("overdue_issues", "number"),
        ("open_tasks", "number"),
        ("overdue_tasks", "number"),
    ),
    "source",
    dimension_where={"project": "project_id = ANY(CAST(:ids AS uuid[]))"},
)
DETAILS = {
    "hours": _TIME_ENTRY,
    "absence_days": _ABSENCE,
    "notion_projects": _NOTION_PROJECT,
    # The ratio counts billable hours, so its records also say which entry is billable.
    "billable_ratio": replace(_TIME_ENTRY, columns=(*_TIME_ENTRY_COLUMNS, ("billable", "boolean"))),
    "pipeline": _DEAL,
    "open_deals": _OPEN_DEAL,
    "open_deal_value": _OPEN_DEAL,
    "deals_by_status": _DEAL,
    "open_tasks": replace(_WORK_ITEM, base_where="NOT completed"),
    "overdue_tasks": replace(_WORK_ITEM, base_where="is_overdue"),
    "task_status": _WORK_ITEM,
    "project_overview": _PROJECT_LINK,
    "delivery_health": _ISSUE,
}


@dataclass(frozen=True)
class Drill:
    sql: str
    params: dict[str, Any]
    columns: list[dict[str, str]]
    notes: list[str]


def build(
    query: WidgetQuery,
    tenant_id: str,
    global_filters: GlobalFilters,
    selected: str | None,
    limit: int | None = None,
) -> Drill:
    """One parameterised SELECT with at most `limit` rows; CompileError when not allowed."""
    limit = limit or MAX_ROWS
    compiled = compile_query(query, tenant_id, global_filters)
    detail = DETAILS.get(compiled.metric)
    if detail is None:
        raise CompileError(f"metric {compiled.metric} has no drill-down")
    dimension = query.dimensions[0] if query.dimensions else None
    if (dimension is None) != (selected is None):
        raise CompileError("set selected when the query has a dimension, and only then")
    where = ["tenant_id = :tenant_id"]
    if detail.base_where:
        where.append(detail.base_where)
    params: dict[str, Any] = {"tenant_id": tenant_id, "limit": limit + 1}

    # The grouping dimension (the selected value) and the filters the compiler applied.
    conditions: list[tuple[str, list[str]]] = []
    if dimension is not None and selected is not None:
        try:
            conditions.append((dimension, [str(uuid.UUID(selected))]))
        except ValueError:
            raise CompileError("selected takes a UUID value") from None
    source = compiled.params.get("dimension")
    conditions += [
        (str(source), ids) for key, ids in compiled.params.items() if key.startswith("ids")
    ]
    for n, (name, ids) in enumerate(conditions):
        clause = detail.dimension_where.get(name)
        if clause is None:
            raise CompileError(f"drill-down takes no dimension {name} for {compiled.metric}")
        params[f"ids{n}"] = ids
        where.append(clause.replace(":ids", f":ids{n}"))
    for key, condition in PERIOD_CONDITIONS.items():
        if key in compiled.params and detail.day is not None:
            params[key] = compiled.params[key]
            where.append(condition.format(day=detail.day))

    names = list(detail.columns)
    select = ", ".join(name for name, _ in names)
    sql = (
        f"SELECT {select} FROM {detail.view} WHERE {' AND '.join(where)}"  # noqa: S608
        f" ORDER BY {detail.order} LIMIT :limit"
    )
    columns = [{"name": name, "type": kind} for name, kind in names]
    return Drill(sql, params, columns, compiled.notes)
