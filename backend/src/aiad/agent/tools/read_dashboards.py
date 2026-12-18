"""Agent tool `read_dashboards`: the own dashboards of the user, and the widgets of one (REQ-042).

The model needs the IDs to propose a change. The tenant and the user come from the session that
the server opens, never from an argument.
"""

import json
from collections.abc import Awaitable, Callable
from uuid import UUID

from langchain_core.tools import BaseTool, StructuredTool, ToolException
from pydantic import BaseModel, Field

from aiad.agent.tools.propose_changes import UNKNOWN_DASHBOARD, BoardLoader

MAX_DASHBOARDS = 50
DESCRIPTION = (
    "Read the dashboards that the user owns. Without dashboard_id: the ID and the title of each"
    " dashboard. With dashboard_id: the widgets of that dashboard, each with its ID, its spec and"
    " its position, and with its SQL when it is on an AI query. Call it before propose_changes"
    " when the user wants to change a dashboard."
)

# The own dashboards of the user as (ID, title).
BoardLister = Callable[[], Awaitable[list[tuple[UUID, str]]]]


class _Args(BaseModel):
    dashboard_id: str | None = Field(
        default=None, description="A dashboard ID; empty lists the dashboards"
    )


def build_read_dashboards_tool(list_boards: BoardLister, load_board: BoardLoader) -> BaseTool:
    async def run(dashboard_id: str | None = None) -> str:
        if not dashboard_id:
            boards = await list_boards()
            return json.dumps(
                {
                    "dashboards": [
                        {"id": str(board_id), "title": title}
                        for board_id, title in boards[:MAX_DASHBOARDS]
                    ],
                    "truncated": len(boards) > MAX_DASHBOARDS,
                }
            )
        try:
            board = await load_board(UUID(dashboard_id))
        except ValueError:
            board = None
        if board is None:
            raise ToolException(UNKNOWN_DASHBOARD)
        widgets = [
            {"id": str(w.id), "spec": w.spec, "x": w.x, "y": w.y}
            | ({} if w.sql is None else {"sql": w.sql})
            for w in board.widgets
        ]
        return json.dumps({"id": dashboard_id, "title": board.title, "widgets": widgets})

    return StructuredTool.from_function(
        coroutine=run,
        name="read_dashboards",
        description=DESCRIPTION,
        args_schema=_Args,
        handle_tool_error=True,
    )
