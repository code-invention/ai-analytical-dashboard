"""Widget source names come from the metric catalog (AIAD-335, REQ-033, REQ-024)."""

from typing import Any

import pytest

from aiad.dashboards.service import _sources


def _spec(query: dict[str, Any]) -> dict[str, Any]:
    return {"query": query}


@pytest.mark.req("REQ-033")
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({"metric": "hours"}, ["moco"]),
        ({"metric": "billable_ratio"}, ["moco"]),
        ({"metric": "pipeline"}, ["hubspot"]),
        ({"metric": "delivery_health"}, ["jira"]),
        ({"metric": "unknown_metric"}, []),
        ({"dataset": "00000000-0000-0000-0000-0000000000d1"}, []),
        ({"metric": "hours", "bogus": 1}, []),
    ],
)
def test_req033_sources_follow_the_metric_catalog(
    query: dict[str, Any], expected: list[str]
) -> None:
    assert _sources(_spec(query)) == expected


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize("spec", [{}, None, {"query": None}])
def test_req024_a_spec_without_a_query_gives_no_sources(spec: Any) -> None:
    assert _sources(spec) == []
