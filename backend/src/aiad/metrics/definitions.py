"""Metric definitions: how AIAD calculates each number that it shows (REQ-020).

The texts ship with the code, next to the calculation that they describe. The list holds only
the metrics that AIAD calculates and shows on the Metrics page. There is no draft and no
approval (Tech Lead, 2026-12-15): the table `app.metric_definition` of migration 0016 is no
longer read or written. A change of a calculation changes its text here in the same commit.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Definition:
    key: str  # the metric key of the query compiler
    title: str
    source: str  # the connector that the data comes from; "apps" for a metric that joins apps
    text: str

    def to_json(self) -> dict[str, str]:
        return {
            "key": self.key,
            "title": self.title,
            "source": self.source,
            "definitionText": self.text,
        }


DEFINITIONS = (
    Definition(
        "hours",
        "Hours",
        "moco",
        "All hours that people logged in MOCO, billable or not. A dashboard counts the days"
        " of its period.",
    ),
    Definition(
        "absence_days",
        "Absence days",
        "moco",
        "The number of days on which a person is absent in MOCO, in the period of the"
        " dashboard. A day with an absence of half a day counts as one day. AIAD stores the"
        " dates only, and no reason of an absence.",
    ),
    Definition(
        "notion_projects",
        "Notion projects",
        "notion",
        "The number of projects in the Notion projects database, in every status.",
    ),
    Definition(
        "pipeline",
        "Deals",
        "hubspot",
        "The number of all HubSpot deals, in every stage.",
    ),
    Definition(
        "open_deals",
        "Open deals",
        "hubspot",
        "The number of HubSpot deals that are not closed. HubSpot decides when a deal is closed:"
        " its stage is a won stage or a lost stage. A chart shows the stages in the order of"
        " the pipeline.",
    ),
    Definition(
        "open_deal_value",
        "Open deal value",
        "hubspot",
        "The sum of the amounts of all open HubSpot deals. A deal without an amount adds"
        " nothing. Amounts in different currencies are added as they are.",
    ),
    Definition(
        "deals_by_status",
        "Deals by status",
        "hubspot",
        "Four figures for each deal owner or stage: the open deals, the won deals, the lost"
        " deals, and the sum of the amounts of the open deals.",
    ),
    Definition(
        "open_tasks",
        "Open tasks",
        "asana",
        "The number of Asana tasks that are not completed. A task of two projects counts in"
        " each project, and once in the total.",
    ),
    Definition(
        "overdue_tasks",
        "Overdue tasks",
        "asana",
        "The number of open Asana tasks with a due date before today.",
    ),
    Definition(
        "task_status",
        "Tasks by status",
        "asana",
        "Three figures for each Asana project: the open tasks, the overdue tasks and the"
        " completed tasks. The completed tasks start 24 months before the first import.",
    ),
    Definition(
        "project_overview",
        "Projects across apps",
        "apps",
        "One row for each AIAD project with a linked MOCO, Jira or Asana project. Hours: the"
        " MOCO hours of the last 30 days. Issues: the open and the overdue Jira issues. Tasks:"
        " the open and the overdue Asana tasks; a task of two linked projects counts once."
        " A figure is empty without a link to that app.",
    ),
    Definition(
        "delivery_health",
        "Delivery health",
        "jira",
        "Three figures for each Jira project. Overdue share: the open issues whose sprint has"
        " ended, divided by all open issues. Sprint completion: the resolved issues divided by"
        " all issues of the latest started sprint. Open bugs: the unresolved issues of the type"
        " Bug.",
    ),
)
