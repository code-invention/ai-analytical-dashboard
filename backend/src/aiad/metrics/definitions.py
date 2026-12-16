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
    source: str  # the connector that the data comes from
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
        "pipeline",
        "Deals",
        "hubspot",
        "The number of all HubSpot deals, in every stage.",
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
