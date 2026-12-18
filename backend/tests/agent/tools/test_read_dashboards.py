"""read_dashboards gives the model the IDs of the own dashboards and their widgets (REQ-042)."""

import json
from uuid import UUID

import pytest

from aiad.agent.tools.propose_changes import UNKNOWN_DASHBOARD, Board
from aiad.agent.tools.read_dashboards import MAX_DASHBOARDS, build_read_dashboards_tool
from aiad.dashboards.changeset import Current

BOARD = UUID("11111111-1111-4111-8111-111111111111")
WIDGET = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
AI_WIDGET = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
SPEC = {"spec_version": 1, "type": "kpi", "title": "Hours", "query": {"metric": "hours"}}
AI_SPEC = {"spec_version": 1, "type": "kpi", "title": "Deals", "query": {"ai_query": True}}


def tool(count: int = 1):  # type: ignore[no-untyped-def]
    async def list_boards() -> list[tuple[UUID, str]]:
        return [(UUID(int=n + 1), f"Board {n + 1}") for n in range(count)]

    async def load_board(dashboard_id: UUID) -> Board | None:
        widgets = [Current(WIDGET, SPEC, 4, 2), Current(AI_WIDGET, AI_SPEC, 0, 5, "SELECT 1 AS n")]
        return Board("Team board", widgets) if dashboard_id == BOARD else None

    return build_read_dashboards_tool(list_boards, load_board)


@pytest.mark.req("REQ-042")
async def test_req042_without_an_id_it_lists_the_own_dashboards() -> None:
    result = json.loads(await tool(2).ainvoke({}))

    assert result == {
        "dashboards": [
            {"id": str(UUID(int=1)), "title": "Board 1"},
            {"id": str(UUID(int=2)), "title": "Board 2"},
        ],
        "truncated": False,
    }


@pytest.mark.req("REQ-042")
async def test_req042_a_long_list_is_cut_and_says_so() -> None:
    result = json.loads(await tool(MAX_DASHBOARDS + 1).ainvoke({}))

    assert len(result["dashboards"]) == MAX_DASHBOARDS
    assert result["truncated"] is True


@pytest.mark.req("REQ-042")
async def test_req042_with_an_id_it_gives_the_widgets_with_their_ids_and_positions() -> None:
    result = json.loads(await tool().ainvoke({"dashboard_id": str(BOARD)}))

    assert result == {
        "id": str(BOARD),
        "title": "Team board",
        "widgets": [
            {"id": str(WIDGET), "spec": SPEC, "x": 4, "y": 2},
            # The model needs the SQL of a widget on an AI query to change that widget.
            {"id": str(AI_WIDGET), "spec": AI_SPEC, "x": 0, "y": 5, "sql": "SELECT 1 AS n"},
        ],
    }


@pytest.mark.req("REQ-042")
@pytest.mark.parametrize("dashboard_id", [str(UUID(int=9)), "not-an-id"])
async def test_req042_a_dashboard_that_is_not_the_users_is_unknown(dashboard_id: str) -> None:
    assert await tool().ainvoke({"dashboard_id": dashboard_id}) == UNKNOWN_DASHBOARD
