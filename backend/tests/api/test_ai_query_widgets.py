"""Widgets on an AI query on a migrated database (REQ-037, REQ-042, REQ-043).

The SQL comes from the model, the user approves it once, and it runs with the access of the user
who looks at the widget. All data here is synthetic.
"""

from typing import Any

import pytest
import structlog
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from aiad.dashboards import ai_query
from aiad.dashboards.apply import BAD_SQL
from aiad.dashboards.service import AI_QUERY_TYPE, NO_AI_QUERY
from api.test_approvals import (
    _approve,
    _chat,
    _execute,
    _pending,
    _query,
    idle,
    propose_message,
)
from api.test_chat import _create, chat_as
from api.test_dashboards import (  # noqa: F401
    ADMIN_ONLY,
    OTHER,
    OWNER,
    SPEC,
    STRANGER,
    VIEWER,
    T,
    client_as,
    db,
)
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.integration

AI_SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "bar",
    "title": "Deals by stage",
    "query": {"ai_query": True},
    "layout": {"w": 6, "h": 4},
}
# No tenant filter: row-level security gives each caller the rows of the own tenant.
SQL = "SELECT stage, sum(deal_count)::int AS deals FROM v_pipeline GROUP BY stage ORDER BY stage"
AI_ADD: dict[str, Any] = {"op": "add", "spec": AI_SPEC, "sql": SQL}
ROWS = [["open", 1], ["won", 2]]  # the deals of tenant T below


@pytest.fixture(autouse=True)
def deals(db: str) -> Any:  # noqa: F811
    """Synthetic deals: three for the tenant of the owner, five for another tenant."""
    engine = create_engine(db)
    seeded = [(T, "won"), (T, "won"), (T, "open")] + [(OTHER, "won")] * 5
    with engine.begin() as conn:
        for n, (tenant, stage) in enumerate(seeded):
            conn.execute(
                text(
                    "INSERT INTO core.deal (tenant_id, source, source_id, name, amount, stage)"
                    " VALUES (:t, 'aiq-test', :s, 'Synthetic deal', 100, :stage)"
                ),
                {"t": tenant, "s": str(n), "stage": stage},
            )
    yield
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.deal WHERE source = 'aiq-test'"))
        for table in ("widget_proposal", "audit_event", "job", "chat_session"):
            conn.execute(text(f"DELETE FROM app.{table}"))  # noqa: S608
    engine.dispose()


async def _proposed(db_url: str, saver: InMemorySaver, *steps: dict[str, Any]) -> str:
    """A chat of the owner that proposes a new dashboard with `steps`; returns the session ID."""
    async with chat_as(db_url, OWNER, None) as http:
        session_id = await _create(http)
    await _chat(db_url, saver, None, session_id, propose_message(list(steps)))
    return session_id


async def _applied(db_url: str, *steps: dict[str, Any]) -> dict[str, Any]:
    """The dashboard after the owner applied a proposal with `steps`."""
    saver = InMemorySaver()
    await _proposed(db_url, saver, *(steps or (AI_ADD,)))
    async with chat_as(db_url, OWNER, idle(db_url, saver)) as http:
        response = await _approve(http, await _pending(http))
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _rows(path: str) -> str:
    return f"/api/widgets/{path}/ai-query"


@pytest.mark.req("REQ-043")
async def test_req043_apply_saves_the_sql_with_the_widget_and_the_spec_holds_the_marker(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    await _proposed(db, saver, AI_ADD)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        nothing_yet = _query(db, "SELECT 1 FROM app.widget")
        response = await _approve(http, item)

    assert item["steps"][0]["sql"] == SQL
    assert nothing_yet == []
    (widget,) = response.json()["widgets"]
    assert widget["spec"]["query"]["ai_query"] is True
    assert (widget["sql"], widget["createdBy"], widget["sources"]) == (SQL, "ai_approved", [])
    ((spec_text, stored),) = _query(db, "SELECT spec::text, ai_sql FROM app.widget")
    assert stored == SQL
    assert "SELECT" not in spec_text


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-066")
async def test_req037_req066_the_rows_come_with_the_access_of_the_user_who_looks(
    db: str,  # noqa: F811
) -> None:
    board = await _applied(db)
    widget_id = board["widgets"][0]["id"]
    async with client_as(db, OWNER) as http:
        own = await http.get(_rows(widget_id))
        await http.post(f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER]})
    async with client_as(db, VIEWER) as http:
        shared = await http.get(_rows(widget_id))
    async with client_as(db, STRANGER, tenant=OTHER) as http:
        other_tenant = await http.get(_rows(widget_id))
    async with client_as(db, ADMIN_ONLY, roles=("admin",)) as http:
        no_management = await http.get(_rows(widget_id))

    assert own.status_code == 200
    assert own.json() == {
        "columns": [{"name": "stage"}, {"name": "deals"}],
        "rows": ROWS,  # never the five deals of the other tenant
        "truncated": False,
    }
    assert own.headers["cache-control"] == "no-store"
    assert shared.json()["rows"] == ROWS
    assert (other_tenant.status_code, no_management.status_code) == (404, 403)


@pytest.mark.req("REQ-042")
async def test_req042_the_preview_reads_the_rows_of_a_step_and_writes_nothing(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    session_id = await _proposed(db, saver, {"op": "add", "spec": SPEC}, AI_ADD)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        base = f"/api/approvals/{item['id']}"
        preview = (await http.get(f"{base}/preview")).json()
        rows = await http.get(f"{base}/steps/1/ai-query", params={"sessionId": session_id})
        metric_step = await http.get(f"{base}/steps/0/ai-query")
        no_step = await http.get(f"{base}/steps/7/ai-query")
        nothing_stored = _query(db, "SELECT 1 FROM app.widget_proposal")
        await http.post(f"{base}/reject")
        decided = await http.get(f"{base}/steps/1/ai-query")
    async with chat_as(db, VIEWER, idle(db, saver)) as other:
        foreign = await other.get(f"{base}/steps/1/ai-query")

    assert [(w["sql"], w["step"]) for w in preview["widgets"]] == [(None, 0), (SQL, 1)]
    assert (rows.status_code, rows.json()["rows"]) == (200, ROWS)
    assert (metric_step.status_code, no_step.status_code) == (404, 404)
    assert nothing_stored == []
    assert (decided.status_code, foreign.status_code) == (409, 403)
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize(
    "step",
    [
        {**AI_ADD, "sql": "SELECT no_such_column FROM v_pipeline"},
        {**AI_ADD, "sql": "SELECT stage, 1 AS salary FROM v_pipeline"},
        {**AI_ADD, "sql": "SELECT stage, deal_count FROM core.deal"},
        {"op": "add", "spec": {**AI_SPEC, "type": "kpi"}, "sql": SQL},
    ],
    ids=["the database refuses it", "a sensitive name", "not a curated view", "wrong shape"],
)
async def test_req037_the_tool_proposes_no_ai_query_that_fails_a_check(
    db: str,  # noqa: F811
    step: dict[str, Any],
) -> None:
    saver = InMemorySaver()
    await _proposed(db, saver, step)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        listing = (await http.get("/api/approvals")).json()

    assert listing == []


@pytest.mark.req("REQ-043")
async def test_req043_apply_checks_the_sql_again_and_writes_nothing_on_a_refusal(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saver = InMemorySaver()
    await _proposed(db, saver, {"op": "add", "spec": SPEC}, AI_ADD)
    # The rules became stricter between the proposal and Apply.
    monkeypatch.setattr(ai_query, "names_sensitive_data", lambda _sql: True)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        response = await _approve(http, await _pending(http))

    assert (response.status_code, response.json()["detail"]) == (409, BAD_SQL)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.dashboard") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_the_browser_cannot_set_the_sql_of_a_widget(db: str) -> None:  # noqa: F811
    board = await _applied(db, AI_ADD, {"op": "add", "spec": SPEC})
    ai, metric = board["widgets"]
    async with client_as(db, OWNER) as http:
        added = await http.post(f"/api/dashboards/{board['id']}/widgets", json=AI_SPEC)
        with_sql = await http.post(
            f"/api/dashboards/{board['id']}/widgets", json={**AI_SPEC, "sql": SQL}
        )
        turned = await http.put(f"/api/widgets/{metric['id']}", json=AI_SPEC)
        batch = await http.post(
            "/api/query", json={"items": [{"widgetId": "w", "query": {"ai_query": True}}]}
        )
        renamed = await http.put(f"/api/widgets/{ai['id']}", json={**AI_SPEC, "title": "Renamed"})
        # The saved SQL passed the shape check for a bar only.
        retyped = await http.put(f"/api/widgets/{ai['id']}", json={**AI_SPEC, "type": "kpi"})
        still = await http.get(_rows(ai["id"]))

    assert (added.status_code, added.json()["detail"]) == (422, NO_AI_QUERY)
    assert (with_sql.status_code, turned.status_code, batch.status_code) == (422, 422, 422)
    assert (renamed.status_code, renamed.json()["sql"]) == (200, SQL)
    assert (retyped.status_code, retyped.json()["detail"]) == (422, AI_QUERY_TYPE)
    assert still.json()["rows"] == ROWS
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 2


@pytest.mark.req("REQ-043")
async def test_req043_a_metric_spec_drops_the_sql_and_a_delete_removes_it(db: str) -> None:  # noqa: F811
    board = await _applied(db, AI_ADD, {**AI_ADD, "spec": {**AI_SPEC, "title": "Second"}})
    first, second = board["widgets"]
    async with client_as(db, OWNER) as http:
        replaced = await http.put(f"/api/widgets/{first['id']}", json=SPEC)
        rows_of_first = await http.get(_rows(first["id"]))
        await http.delete(f"/api/widgets/{second['id']}")
        rows_of_second = await http.get(_rows(second["id"]))

    assert (replaced.status_code, replaced.json()["sql"]) == (200, None)
    assert (rows_of_first.status_code, rows_of_second.status_code) == (404, 404)
    assert _query(db, "SELECT ai_sql FROM app.widget") == [(None,)]


@pytest.mark.req("REQ-033")
async def test_req033_a_copy_of_the_dashboard_keeps_the_ai_query(db: str) -> None:  # noqa: F811
    board = await _applied(db)
    async with client_as(db, OWNER) as http:
        await http.post(f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER]})
    async with client_as(db, VIEWER) as http:
        copy = (await http.post(f"/api/dashboards/{board['id']}/copy")).json()
        rows = await http.get(_rows(copy["widgets"][0]["id"]))

    assert copy["widgets"][0]["sql"] == SQL
    assert copy["widgets"][0]["id"] != board["widgets"][0]["id"]
    assert rows.json()["rows"] == ROWS


@pytest.mark.req("REQ-043")
async def test_req043_a_change_step_gives_the_widget_new_sql(db: str) -> None:  # noqa: F811
    board = await _applied(db)
    widget_id = board["widgets"][0]["id"]
    new_sql = "SELECT stage, count(*)::int AS groups FROM v_pipeline GROUP BY stage ORDER BY stage"
    step = {"op": "change", "widget_id": widget_id, "spec": AI_SPEC, "sql": new_sql}
    saver = InMemorySaver()
    async with chat_as(db, OWNER, None) as http:
        session_id = await _create(http)
    await _chat(db, saver, board["id"], session_id, propose_message([step], board["id"]))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        preview = (await http.get(f"/api/approvals/{item['id']}/preview")).json()
        response = await _approve(http, item)

    assert [(w["id"], w["sql"], w["step"]) for w in preview["widgets"]] == [(widget_id, new_sql, 0)]
    assert [(w["id"], w["sql"]) for w in response.json()["widgets"]] == [(widget_id, new_sql)]


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize(
    ("sql", "status", "detail", "logged"),
    [
        (
            "SELECT no_such_column FROM v_pipeline",
            422,
            "The database rejected the query",
            ["UndefinedColumn"],
        ),
        ("SELECT stage, 1 AS salary FROM v_pipeline", 422, "is not allowed", []),
        ("SELECT count(*) FROM generate_series(1, 200000000) AS n", 504, "time limit", []),
    ],
    ids=["the view changed", "the rules changed", "too slow"],
)
async def test_req037_a_saved_query_that_fails_gives_a_plain_error(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    sql: str,
    status: int,
    detail: str,
    logged: list[str],
) -> None:
    board = await _applied(db)
    # Saved SQL that was good at Apply and is not good now.
    _execute(db, "UPDATE app.widget SET ai_sql = :saved", saved=sql)
    monkeypatch.setenv("AI_SQL_TIMEOUT_MS", "200")
    async with client_as(db, OWNER) as http:
        # Inside the client: the start of the app sets up the logging again.
        with structlog.testing.capture_logs() as logs:
            response = await http.get(_rows(board["widgets"][0]["id"]))

    assert response.status_code == status
    assert detail in response.json()["detail"]
    assert "no_such_column" not in response.text  # the database text stays on the server
    # An operator finds a database error by its class; the log has no SQL and no row.
    failed = [entry for entry in logs if entry["event"] == "ai_query_failed"]
    assert [entry["error_type"] for entry in failed] == logged
    assert "no_such_column" not in str(logs)


@pytest.mark.req("REQ-037")
async def test_req037_a_widget_shows_a_limited_number_of_rows(db: str) -> None:  # noqa: F811
    many = {
        "op": "add",
        "spec": {**AI_SPEC, "type": "table"},
        "sql": "SELECT n FROM generate_series(1, 600) AS n",
    }
    board = await _applied(db, many)
    async with client_as(db, OWNER) as http:
        body = (await http.get(_rows(board["widgets"][0]["id"]))).json()

    assert (len(body["rows"]), body["truncated"]) == (ai_query.ROW_CAP, True)


@pytest.mark.req("REQ-043")
def test_req043_the_database_keeps_the_marker_and_the_sql_together(db: str) -> None:  # noqa: F811
    engine = create_engine(db)
    insert = text(
        "INSERT INTO app.dashboard (id, tenant_id, owner_id, title)"
        " VALUES ('11111111-1111-4111-8111-111111111111', :t, :u, 'Synthetic board')"
    )
    widget = text(
        "INSERT INTO app.widget (tenant_id, dashboard_id, spec, ai_sql)"
        " VALUES (:t, '11111111-1111-4111-8111-111111111111', CAST(:spec AS jsonb), :sql)"
    )
    marker = '{"query": {"ai_query": true}}'
    with engine.begin() as conn:
        conn.execute(insert, {"t": T, "u": OWNER})
    for spec, sql in ((marker, None), ('{"query": {"metric": "hours"}}', "SELECT 1"), (marker, "")):
        with pytest.raises(IntegrityError, match="widget_ai_sql_check"), engine.begin() as conn:
            conn.execute(widget, {"t": T, "spec": spec, "sql": sql})
    with engine.begin() as conn:
        conn.execute(widget, {"t": T, "spec": marker, "sql": "SELECT 1"})
    engine.dispose()
