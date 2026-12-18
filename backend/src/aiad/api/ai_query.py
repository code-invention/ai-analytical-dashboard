"""The answer of one AI query of a widget, for the signed-in user (REQ-037).

No route takes SQL. A caller finds the SQL on the server (the widget row, or a step of a pending
proposal in the checkpoint of the user) and passes it here.
"""

import psycopg
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from aiad.agent.sql_guard import SqlRejectedError
from aiad.agent.tools.run_curated_sql import SqlTimeoutError
from aiad.auth.session import problem
from aiad.config import Settings
from aiad.dashboards import ai_query
from aiad.tenancy.context import TenantContext


async def answer(request: Request, context: TenantContext, sql: str) -> Response:
    """The rows of `sql`, read with the access of the caller. Call it with no open session:
    the run opens its own, so a request holds one connection at a time."""
    settings: Settings = request.app.state.settings
    path = request.url.path
    try:
        body = await ai_query.run(
            request.app.state.engine, context, sql, timeout_ms=settings.ai_sql_timeout_ms
        )
    except SqlRejectedError:
        return problem(422, "Query not allowed", "The query of the widget is not allowed.", path)
    except SqlTimeoutError:
        return problem(504, "Query timed out", "The query ran longer than the time limit.", path)
    except psycopg.Error:
        # The database text can name columns: it goes to the log of the API, not to the browser.
        return problem(422, "Query failed", "The database rejected the query of the widget.", path)
    return JSONResponse(body, headers={"Cache-Control": "no-store"})
