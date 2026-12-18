"""Charts in chat answers on a migrated database (REQ-035, REQ-037, REQ-043).

The AI shows a chart with show_chart. The Chat page names the chart by session and chart ID: the
spec and the SQL stay on the server. All data here is synthetic.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from agent.test_graph import model
from aiad.agent.graph import build_graph
from aiad.agent.tools.show_chart import make_show_chart
from aiad.api.chat import Turn, TurnFactory
from aiad.dashboards import ai_query
from aiad.dashboards.answer_chart import BAD_SQL, TOO_MANY_AI_QUERIES
from aiad.dashboards.changeset import MAX_AI_QUERIES
from api.test_ai_query_widgets import AI_SPEC, ROWS, SQL, deals  # noqa: F401
from api.test_approvals import _execute, _query
from api.test_chat import _create, chat_as, parse
from api.test_dashboards import (  # noqa: F401
    ADMIN_ONLY,
    OWNER,
    SPEC,
    VIEWER,
    T,
    db,
)
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

LINE: dict[str, Any] = {
    "spec_version": 1,
    "type": "line",
    "title": "Hours per month",
    "query": {"metric": "hours", "time_range": "2026-01/2026-06"},
    "layout": {"w": 6, "h": 4},
}
ANSWER = AIMessage("Here it is.")
AI_KPI = json.dumps({**AI_SPEC, "type": "kpi", "title": "Synthetic count"})
# A saved widget on an AI query, written past the API.
AI_WIDGET = (
    "INSERT INTO app.widget (tenant_id, dashboard_id, spec, x, y, ai_sql)"
    " VALUES (:t, :d, CAST(:spec AS jsonb), 0, 0, 'SELECT 1 AS n')"
)


def show(spec: dict[str, Any], sql: str | None = None) -> AIMessage:
    args = {"spec": spec, **({"sql": sql} if sql else {})}
    return AIMessage("", tool_calls=[{"name": "show_chart", "args": args, "id": "x"}])


def turns(db_url: str, saver: InMemorySaver, *script: AIMessage) -> TurnFactory:
    """Like the real factory: show_chart tries the SQL of a chart as the user of the turn."""

    @asynccontextmanager
    async def open_turn(context: Any, **_: Any) -> AsyncIterator[Turn]:
        engine = create_async_engine(role_url(db_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

        async def sql_problem(sql: str, kind: str) -> str | None:
            return await ai_query.problem(engine, context, sql, kind, timeout_ms=10_000)

        tool = make_show_chart(sql_problem=sql_problem)
        try:
            yield Turn(build_graph(model(*script), [tool], saver))
        finally:
            await engine.dispose()

    return open_turn


@asynccontextmanager
async def answered(
    db_url: str, *script: AIMessage, user: str = OWNER
) -> AsyncIterator[tuple[httpx.AsyncClient, str, httpx.Response]]:
    """A chat of the owner after one question. The fake model gives the call of its first reply
    the chart ID "c0", and the call of its second reply "c1"."""
    saver = InMemorySaver()
    async with chat_as(db_url, user, turns(db_url, saver, *script, ANSWER)) as http:
        session_id = await _create(http)
        response = await http.post(
            f"/api/chat/sessions/{session_id}/messages", json={"text": "Show it"}
        )
        yield http, session_id, response


def _chart(session_id: str, chart_id: str = "c0") -> str:
    return f"/api/chat/sessions/{session_id}/charts/{chart_id}"


@pytest.fixture(autouse=True)
def _wipe(db: str) -> Any:  # noqa: F811
    yield
    engine = create_engine(db)
    with engine.begin() as conn:
        for table in ("chat_session", "audit_event"):
            conn.execute(text(f"DELETE FROM app.{table}"))  # noqa: S608
    engine.dispose()


@pytest.mark.req("REQ-035")
@pytest.mark.req("REQ-040")
async def test_req035_req040_the_answer_carries_the_chart_and_the_history_keeps_it(
    db: str,  # noqa: F811
) -> None:
    async with answered(db, show(LINE)) as (http, session_id, response):
        history = (await http.get(f"/api/chat/sessions/{session_id}")).json()["messages"]

    (widget,) = [data["widget"] for name, data in parse(response.text) if name == "widget"]
    assert (widget["id"], widget["sessionId"], widget["sql"]) == ("c0", session_id, None)
    assert widget["spec"]["query"] == {**widget["spec"]["query"], "metric": "hours"}
    assert [(m["role"], m["text"]) for m in history] == [
        ("user", "Show it"),
        ("assistant", "Here it is."),
    ]
    assert history[1]["widgets"] == [widget]
    assert "widgets" not in history[0]
    assert _query(db, "SELECT 1 FROM app.widget") == []  # a chart in an answer saves nothing


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-066")
async def test_req037_req066_the_rows_of_a_chart_on_an_ai_query_come_by_reference(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
) -> None:
    async with answered(db, show(AI_SPEC, SQL), show(LINE)) as (http, session_id, response):
        rows = await http.get(f"{_chart(session_id)}/ai-query")
        metric_chart = await http.get(f"{_chart(session_id, 'c1')}/ai-query")
        no_chart = await http.get(f"{_chart(session_id, 'c7')}/ai-query")
        no_session = await http.get(f"{_chart(str(uuid4()))}/ai-query")
    async with chat_as(db, VIEWER, turns(db, InMemorySaver(), ANSWER)) as other:
        foreign = await other.get(f"{_chart(session_id)}/ai-query")
    async with chat_as(db, ADMIN_ONLY, None, roles=("admin",)) as admin:
        no_management = await admin.get(f"{_chart(session_id)}/ai-query")

    shown = [data["widget"] for name, data in parse(response.text) if name == "widget"]
    assert [(w["id"], w["sql"]) for w in shown] == [("c0", SQL), ("c1", None)]
    assert rows.status_code == 200
    assert rows.json() == {
        "columns": [{"name": "stage"}, {"name": "deals"}],
        "rows": ROWS,  # never the deals of the other tenant
        "truncated": False,
    }
    assert rows.headers["cache-control"] == "no-store"
    assert (metric_chart.status_code, no_chart.status_code, no_session.status_code) == (404,) * 3
    assert (foreign.status_code, no_management.status_code) == (404, 403)


@pytest.mark.req("REQ-043")
@pytest.mark.req("REQ-055")
async def test_req043_req055_add_to_a_new_dashboard_saves_the_chart_and_an_audit_row(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
) -> None:
    async with answered(db, show(AI_SPEC, SQL)) as (http, session_id, _):
        added = await http.post(f"{_chart(session_id)}/add", json={"title": " Pipeline "})
        board = (await http.get(f"/api/dashboards/{added.json()['dashboardId']}")).json()

    assert added.status_code == 201
    body = added.json()
    assert (body["title"], board["title"]) == ("Pipeline", "Pipeline")
    (widget,) = board["widgets"]
    assert body["widget"] == widget
    assert widget["spec"]["query"]["ai_query"] is True
    assert (widget["sql"], widget["createdBy"], widget["x"], widget["y"]) == (
        SQL,
        "ai_approved",
        0,
        0,
    )
    assert _query(db, "SELECT ai_sql FROM app.widget") == [(SQL,)]
    audit = _query(db, "SELECT step_type, tool_name, input_summary, user_id FROM app.audit_event")
    assert [tuple(row) for row in audit] == [
        ("approval", "show_chart", f"chart c0 added to dashboard {board['id']}", OWNER)
    ]


@pytest.mark.req("REQ-043")
async def test_req043_add_to_an_own_dashboard_puts_the_chart_below_its_widgets(
    db: str,  # noqa: F811
) -> None:
    async with answered(db, show(LINE)) as (http, session_id, _):
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        await http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC)
        added = await http.post(f"{_chart(session_id)}/add", json={"dashboardId": board["id"]})
        again = await http.post(f"{_chart(session_id)}/add", json={"dashboardId": board["id"]})
        widgets = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"]

    assert (added.status_code, again.status_code) == (201, 201)
    assert added.json()["dashboardId"] == board["id"]
    assert [(w["spec"]["title"], w["y"], w["createdBy"], w["sql"]) for w in widgets] == [
        ("Synthetic hours", 0, "user", None),
        ("Hours per month", 3, "ai_approved", None),
        ("Hours per month", 7, "ai_approved", None),
    ]


@pytest.mark.req("REQ-043")
@pytest.mark.req("REQ-066")
async def test_req043_req066_add_is_refused_without_a_write_when_the_request_is_not_allowed(
    db: str,  # noqa: F811
) -> None:
    async with chat_as(db, VIEWER, None) as other:
        theirs = (await other.post("/api/dashboards", json={"title": "Of the viewer"})).json()
        await other.post(f"/api/dashboards/{theirs['id']}/shares", json={"userIds": [OWNER]})
    async with answered(db, show(LINE)) as (http, session_id, _):
        add = f"{_chart(session_id)}/add"
        shared = await http.post(add, json={"dashboardId": theirs["id"]})
        unknown = await http.post(add, json={"dashboardId": str(uuid4())})
        both = await http.post(add, json={"dashboardId": theirs["id"], "title": "New"})
        neither = await http.post(add, json={})
        with_spec = await http.post(add, json={"title": "New", "spec": SPEC})
        with_sql = await http.post(add, json={"title": "New", "sql": SQL})
        no_chart = await http.post(f"{_chart(session_id, 'c7')}/add", json={"title": "New"})
        no_csrf = await http.post(add, json={"title": "New"}, headers={"X-CSRF-Token": ""})
    async with chat_as(db, VIEWER, turns(db, InMemorySaver(), ANSWER)) as other:
        foreign = await other.post(add, json={"title": "New"})

    assert (shared.status_code, unknown.status_code) == (403, 404)
    assert [r.status_code for r in (both, neither, with_spec, with_sql)] == [422] * 4
    assert (no_chart.status_code, foreign.status_code, no_csrf.status_code) == (404, 404, 403)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT title FROM app.dashboard") == [("Of the viewer",)]
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-037")
async def test_req037_add_checks_the_sql_again_and_writes_nothing_on_a_refusal(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with answered(db, show(AI_SPEC, SQL)) as (http, session_id, _):
        # The rules for SQL changed after the answer: the chart of before no longer passes.
        monkeypatch.setattr(ai_query, "names_sensitive_data", lambda _: True)
        refused = await http.post(f"{_chart(session_id)}/add", json={"title": "Pipeline"})

    assert refused.status_code == 422
    assert refused.json()["detail"] == BAD_SQL
    assert _query(db, "SELECT 1 FROM app.dashboard") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_full_dashboard_takes_no_more_chart_on_an_ai_query(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
) -> None:
    async with answered(db, show(AI_SPEC, SQL), show(LINE)) as (http, session_id, _):
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        for _n in range(MAX_AI_QUERIES):
            _execute(db, AI_WIDGET, t=T, d=UUID(board["id"]), spec=AI_KPI)
        target = {"dashboardId": board["id"]}
        full = await http.post(f"{_chart(session_id)}/add", json=target)
        metric = await http.post(f"{_chart(session_id, 'c1')}/add", json=target)

    assert (full.status_code, full.json()["detail"]) == (422, TOO_MANY_AI_QUERIES)
    assert metric.status_code == 201
    assert _query(db, "SELECT count(*) FROM app.widget") == [(MAX_AI_QUERIES + 1,)]


@pytest.mark.req("REQ-043")
async def test_req043_add_waits_for_an_open_write_and_counts_the_ai_queries_after_it(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
) -> None:
    """Without the hold on the dashboard, two adds at the same time both count one free
    place and both write."""
    engine = create_engine(db)
    async with answered(db, show(AI_SPEC, SQL)) as (http, session_id, _):
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        widget = {"t": T, "d": UUID(board["id"]), "spec": AI_KPI}
        for _n in range(MAX_AI_QUERIES - 1):
            _execute(db, AI_WIDGET, **widget)
        with engine.begin() as other:
            # Another add holds the dashboard and writes the last widget that fits.
            other.execute(text("SELECT 1 FROM app.dashboard FOR NO KEY UPDATE"))
            adding = asyncio.create_task(
                http.post(f"{_chart(session_id)}/add", json={"dashboardId": board["id"]})
            )
            await asyncio.sleep(0.5)
            waited = not adding.done()
            other.execute(text(AI_WIDGET), widget)
        full = await adding
    engine.dispose()

    assert waited
    assert (full.status_code, full.json()["detail"]) == (422, TOO_MANY_AI_QUERIES)
    assert _query(db, "SELECT count(*) FROM app.widget") == [(MAX_AI_QUERIES,)]


@pytest.mark.req("REQ-035")
@pytest.mark.parametrize(
    "refused",
    [
        show({**LINE, "query": {"metric": "happiness"}}),
        show(AI_SPEC, "SELECT stage, 1 AS salary FROM v_pipeline"),
        show(AI_SPEC, "SELECT no_such_column FROM v_pipeline"),
        show({**AI_SPEC, "type": "kpi"}, SQL),
    ],
    ids=["unknown metric", "a sensitive name", "the database refuses it", "wrong shape"],
)
async def test_req035_a_chart_that_the_tool_refused_is_no_chart_anywhere(
    db: str,  # noqa: F811
    deals: None,  # noqa: F811
    refused: AIMessage,
) -> None:
    async with answered(db, refused) as (http, session_id, response):
        history = (await http.get(f"/api/chat/sessions/{session_id}")).json()["messages"]
        rows = await http.get(f"{_chart(session_id)}/ai-query")
        added = await http.post(f"{_chart(session_id)}/add", json={"title": "New"})

    assert not [name for name, _ in parse(response.text) if name == "widget"]
    assert all("widgets" not in message for message in history)
    assert (rows.status_code, added.status_code) == (404, 404)
    assert _query(db, "SELECT 1 FROM app.dashboard") == []
