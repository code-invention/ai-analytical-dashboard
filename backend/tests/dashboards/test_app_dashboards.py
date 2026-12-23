"""The dashboard of each connected app, and the screen of each stored entity (AIAD-535).

A connector stores an entity only when a screen shows it, or when `SCREENS` names the reason for
the gap. So a new entity cannot go unseen: the coverage test fails until someone decides.
"""

from collections.abc import Iterable, Mapping

import pytest

from aiad.connectors.asana import connector as asana
from aiad.connectors.asana.mapping import ALLOWLISTS as ASANA
from aiad.connectors.hubspot import connector as hubspot
from aiad.connectors.hubspot.mapping import ALLOWLISTS as HUBSPOT
from aiad.connectors.jira import connector as jira
from aiad.connectors.jira.mapping import ALLOWLISTS as JIRA
from aiad.connectors.moco import connector as moco
from aiad.connectors.teamos import connector as teamos
from aiad.connectors.teamos.mapping import ALLOWLISTS as TEAMOS
from aiad.dashboards.prebuilt import APP_DASHBOARDS, load_app_dashboard
from aiad.metrics.compiler import DEFERRED, METRICS, compile_query

pytestmark = pytest.mark.req("REQ-094")
T = "app-dashboard-test"
TITLES = {
    "moco": "MOCO",
    "notion": "Notion",
    "jira": "Jira",
    "hubspot": "HubSpot",
    "asana": "Asana",
}
# What each connector stores, by the source name of the sync.
ENTITIES: Mapping[str, Iterable[str]] = {
    moco.SOURCE: moco.DESCRIPTION.entities,
    teamos.SOURCE: TEAMOS,
    jira.SOURCE: JIRA,
    hubspot.SOURCE: HUBSPOT,
    asana.SOURCE: ASANA,
}
# The screen of each stored entity. A tuple names the metrics of the dashboard of the app that
# show the entity. A text names another page ("page: ...") or a known gap and its reason
# ("none: ..."). A gap is a decision, not a default: add one only with its reason.
SCREENS: Mapping[tuple[str, str], tuple[str, ...] | str] = {
    ("moco", "user"): ("hours", "absence_days"),
    ("moco", "time_entry"): ("hours",),
    ("moco", "absence"): ("absence_days",),
    # The name of the client and of the project of the hours.
    ("moco", "customer"): ("hours",),
    ("moco", "project"): ("hours",),
    ("moco", "employment"): "none: target hours feed utilization, and utilization is deferred",
    ("moco", "task"): "none: no view reads the MOCO tasks",
    ("moco", "budget"): "none: budget burn is deferred",
    ("moco", "invoice"): "none: revenue is deferred",
    ("moco", "planned_billing"): "none: the revenue forecast is deferred",
    ("moco", "cost_rate"): "none: the project margin is deferred",
    ("notion", "client"): ("notion_projects",),
    ("notion", "project"): ("notion_projects",),
    ("notion", "document"): "page: Client 360 and the search of the AI chat",
    ("jira", "issue"): ("delivery_health",),
    ("jira", "sprint"): ("delivery_health",),
    ("jira", "issue_status_change"): "none: no view reads the status changes",
    ("hubspot", "deal"): ("pipeline", "open_deals", "open_deal_value", "deals_by_status"),
    ("hubspot", "pipeline_stage"): ("open_deals", "open_deal_value"),
    ("hubspot", "owner"): ("deals_by_status",),
    ("hubspot", "company"): "page: Client 360",
    ("hubspot", "deal_company"): "page: Client 360",
    ("asana", "project"): ("open_tasks", "task_status"),
    ("asana", "task"): ("open_tasks", "overdue_tasks", "task_status"),
}


def _undecided(
    entities: Mapping[str, Iterable[str]], screens: Mapping[tuple[str, str], object]
) -> list[tuple[str, str]]:
    """The stored entities without a screen and without a named gap."""
    stored = {(source, entity) for source, names in entities.items() for entity in names}
    return sorted(stored - set(screens))


def test_req094_each_connector_has_a_dashboard_with_the_name_of_its_app() -> None:
    assert set(APP_DASHBOARDS) == set(ENTITIES)
    assert {source: load_app_dashboard(source)[0] for source in APP_DASHBOARDS} == TITLES


@pytest.mark.parametrize("source", sorted(TITLES))
def test_req094_each_widget_of_an_app_dashboard_compiles_and_reads_that_app_only(
    source: str,
) -> None:
    _, widgets = load_app_dashboard(source)
    assert widgets
    for widget in widgets:
        metric = widget.query.metric
        assert metric is not None
        assert metric not in DEFERRED
        # No widget of the dashboard needs a second connector.
        assert METRICS[metric].sources == (source,)
        assert compile_query(widget.query, T).sql


@pytest.mark.parametrize("source", sorted(TITLES))
def test_req094_each_row_of_an_app_dashboard_fills_the_twelve_columns(source: str) -> None:
    _, widgets = load_app_dashboard(source)
    rows: list[int] = []
    used = 12
    for widget in widgets:
        if used + widget.layout.w > 12:
            rows.append(0)
            used = 0
        rows[-1] += widget.layout.w
        used += widget.layout.w
    assert set(rows) == {12}


def test_req094_each_stored_entity_has_a_screen_or_a_named_gap() -> None:
    assert _undecided(ENTITIES, SCREENS) == []
    for (source, entity), screen in SCREENS.items():
        # No entry for an entity that a connector does not store any more.
        assert entity in ENTITIES[source], f"{source} does not store {entity}"
        if isinstance(screen, str):
            kind, _, text = screen.partition(": ")
            assert kind in ("page", "none"), (source, entity)
            assert text.strip(), (source, entity)
            continue
        shown = {w.query.metric for w in load_app_dashboard(source)[1]}
        assert screen, (source, entity)
        assert set(screen) <= shown, f"the {source} dashboard does not show {entity}"


def test_req094_a_new_entity_without_a_screen_fails_the_check() -> None:
    grown = {**ENTITIES, "asana": [*ENTITIES["asana"], "portfolio"]}
    assert _undecided(grown, SCREENS) == [("asana", "portfolio")]
