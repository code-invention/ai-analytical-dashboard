"""Approvals on a migrated database (REQ-042, REQ-043, REQ-055): apply after a matching approval."""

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

from agent.test_graph import get_metric, model
from aiad.agent.compose import build_dashboard_tools, proposal_decision
from aiad.agent.graph import build_graph
from aiad.agent.tools.propose_changes import make_close_call
from aiad.api.chat import Turn, TurnFactory
from aiad.dashboards import ai_query
from aiad.dashboards.apply import OLD_KIND, STALE
from aiad.dashboards.changeset import ChangeSet, changes_hash, state_hash
from aiad.dashboards.proposal import parse
from aiad.tenancy.context import tenant_session
from api.test_chat import _create, chat_as
from api.test_dashboards import OWNER, SPEC, STRANGER, VIEWER, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

NEW_SPEC: dict[str, Any] = {**SPEC, "title": "Proposed hours"}
ADD: dict[str, Any] = {"op": "add", "spec": NEW_SPEC}


def propose_message(steps: list[dict[str, Any]], board: str | None = None) -> AIMessage:
    target = {"dashboard_id": board} if board else {"new_title": "Team hours"}
    args: dict[str, Any] = {**target, "steps": steps}
    return AIMessage("", tool_calls=[{"name": "propose_changes", "args": args, "id": "call-1"}])


def factory(db_url: str, saver: InMemorySaver, *script: AIMessage) -> TurnFactory:
    """Like the real factory: the dashboard tools read the database as the user of the turn."""

    @asynccontextmanager
    async def open_turn(
        context: Any, *, dashboard_id: UUID | None = None, cap_each_model_call: bool = False
    ) -> AsyncIterator[Turn]:
        engine = create_async_engine(role_url(db_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

        def open_session() -> Any:
            return tenant_session(engine, context)

        async def sql_problem(sql: str, kind: str) -> str | None:
            return await ai_query.problem(engine, context, sql, kind, timeout_ms=10_000)

        tools = build_dashboard_tools(open_session, context, dashboard_id, sql_problem)
        close = make_close_call(proposal_decision(open_session))
        try:
            yield Turn(build_graph(model(*script), [get_metric, *tools], saver, close_call=close))
        finally:
            await engine.dispose()

    return open_turn


async def _chat(
    db_url: str, saver: InMemorySaver, board: str | None, session_id: str, message: AIMessage
) -> None:
    turns = factory(db_url, saver, message, AIMessage("Done."))
    body = {"text": "Build it", **({"dashboardId": board} if board else {})}
    async with chat_as(db_url, OWNER, turns) as http:
        await http.post(f"/api/chat/sessions/{session_id}/messages", json=body)


async def _board(db_url: str, *specs: dict[str, Any]) -> tuple[str, list[dict[str, Any]], str]:
    """Owner has a dashboard with widgets and a chat session; returns their IDs and widgets."""
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        widgets = [
            (await http.post(f"/api/dashboards/{board['id']}/widgets", json=spec)).json()
            for spec in specs
        ]
        session_id = await _create(http)
    return str(board["id"]), widgets, session_id


async def _propose(db_url: str, saver: InMemorySaver) -> str:
    """A chat of the owner paused on a proposal that adds one widget; returns the dashboard ID."""
    board, _, session_id = await _board(db_url)
    await _chat(db_url, saver, board, session_id, propose_message([ADD], board))
    return board


async def _propose_change(db_url: str, saver: InMemorySaver) -> tuple[str, dict[str, Any]]:
    board, (widget,), session_id = await _board(db_url, SPEC)
    steps = [{"op": "change", "widget_id": widget["id"], "spec": NEW_SPEC}]
    await _chat(db_url, saver, board, session_id, propose_message(steps, board))
    return board, widget


def idle(db_url: str, saver: InMemorySaver) -> TurnFactory:
    return factory(db_url, saver, AIMessage("Applied."))


async def _pending(http: httpx.AsyncClient) -> dict[str, Any]:
    listing = (await http.get("/api/approvals")).json()
    assert len(listing) == 1
    item: dict[str, Any] = listing[0]
    return item


def _query(db_url: str, sql: str) -> list[Any]:
    engine = create_engine(db_url)
    with engine.begin() as conn:
        rows = list(conn.execute(text(sql)).all())
    engine.dispose()
    return rows


def _execute(db_url: str, sql: str, **params: Any) -> None:
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text(sql), params)
    engine.dispose()


async def _approve(http: httpx.AsyncClient, item: dict[str, Any], **kw: Any) -> httpx.Response:
    return await http.post(
        f"/api/approvals/{item['id']}/approve", json={"hash": item["hash"]}, **kw
    )


async def _register(http: httpx.AsyncClient, item: dict[str, Any]) -> None:
    """A wrong-hash approve stores the proposal (and changes nothing else)."""
    response = await http.post(f"/api/approvals/{item['id']}/approve", json={"hash": "0" * 64})
    assert response.status_code == 409


def _widgets(db_url: str) -> list[tuple[Any, ...]]:
    rows = _query(
        db_url,
        "SELECT spec->>'title', x, y, (spec->'layout'->>'w')::int, created_by FROM app.widget"
        " ORDER BY y, x",
    )
    return [tuple(r) for r in rows]


@pytest.fixture(autouse=True)
def _wipe(db: str) -> Any:  # noqa: F811
    yield
    engine = create_engine(db)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.chat_session"))
        conn.execute(text("DELETE FROM app.audit_event"))
        conn.execute(text("DELETE FROM app.job"))
    engine.dispose()


@pytest.mark.req("REQ-043")
async def test_req043_list_shows_the_pending_proposal_and_changes_no_state(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await http.get("/api/approvals")
    async with chat_as(db, VIEWER, idle(db, saver)) as other:
        others = (await other.get("/api/approvals")).json()

    assert item["status"] == "pending"
    assert (item["dashboardId"], item["isNewDashboard"]) == (dashboard, False)
    assert item["dashboardTitle"] == "Synthetic board"
    assert [(s["op"], s["spec"]["title"]) for s in item["steps"]] == [("add", "Proposed hours")]
    assert item["current"] == {}
    assert "user_id" not in json.dumps(item)
    assert others == []
    assert _query(db, "SELECT 1 FROM app.widget_proposal") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
async def test_req043_approve_applies_the_widget_and_audits(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        response = await _approve(http, item)
        again = await _approve(http, item)
        after = (await http.get("/api/approvals")).json()

    assert response.status_code == 200
    assert response.json()["id"] == dashboard
    (widget,) = response.json()["widgets"]
    assert (widget["spec"]["title"], widget["createdBy"]) == ("Proposed hours", "ai_approved")
    assert again.status_code == 409
    assert after == []
    rows = _query(db, "SELECT status, approver_id::text FROM app.widget_proposal")
    assert [tuple(r) for r in rows] == [("approved", OWNER)]
    audit = _query(db, "SELECT step_type, user_id, status FROM app.audit_event")
    assert [tuple(r) for r in audit] == [("approval", OWNER, "ok")]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-043")
async def test_req043_a_new_dashboard_is_created_with_its_widgets_in_rows(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    async with chat_as(db, OWNER, None) as http:
        session_id = await _create(http)
    steps = [
        {"op": "add", "spec": {**SPEC, "title": "One"}},
        {"op": "add", "spec": {**SPEC, "title": "Two", "layout": {"w": 4, "h": 5}}},
        {"op": "add", "spec": {**SPEC, "title": "Three", "layout": {"w": 6, "h": 3}}},
    ]
    await _chat(db, saver, None, session_id, propose_message(steps))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        nothing_yet = _query(db, "SELECT 1 FROM app.dashboard")
        response = await _approve(http, item)

    assert (item["dashboardId"], item["isNewDashboard"]) == (None, True)
    assert item["dashboardTitle"] == "Team hours"
    assert nothing_yet == []
    assert response.status_code == 200
    assert response.json()["title"] == "Team hours"
    assert _widgets(db) == [
        ("One", 0, 0, 4, "ai_approved"),
        ("Two", 4, 0, 4, "ai_approved"),
        ("Three", 0, 5, 6, "ai_approved"),
    ]
    stored = _query(db, "SELECT dashboard_id::text FROM app.widget_proposal")
    assert stored[0][0] == response.json()["id"]


@pytest.mark.req("REQ-043")
async def test_req043_one_approval_changes_removes_moves_and_adds(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, widgets, session_id = await _board(
        db,
        {**SPEC, "title": "Keep"},
        {**SPEC, "title": "Old"},
        {**SPEC, "title": "Gone"},
        {**SPEC, "title": "Mover"},
    )
    keep, old, gone, mover = (w["id"] for w in widgets)
    steps = [
        {"op": "change", "widget_id": old, "spec": {**SPEC, "title": "New", "type": "bar"}},
        {"op": "remove", "widget_id": gone},
        {"op": "move", "widget_id": mover, "x": 6, "y": 0, "w": 6, "h": 2},
        ADD,
    ]
    await _chat(db, saver, board, session_id, propose_message(steps, board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        response = await _approve(http, item)

    assert set(item["current"]) == {old, gone, mover}
    assert response.status_code == 200
    by_id = {w["id"]: w for w in response.json()["widgets"]}
    assert gone not in by_id
    assert (by_id[keep]["spec"]["title"], by_id[keep]["createdBy"]) == ("Keep", "user")
    assert (by_id[old]["spec"]["type"], by_id[old]["createdBy"]) == ("bar", "ai_approved")
    assert (by_id[mover]["x"], by_id[mover]["y"]) == (6, 0)
    assert by_id[mover]["spec"]["layout"] == {"w": 6, "h": 2}
    assert by_id[mover]["createdBy"] == "user"
    added = [w for w in by_id.values() if w["spec"]["title"] == "Proposed hours"]
    assert [(w["x"], w["createdBy"]) for w in added] == [(0, "ai_approved")]
    assert added[0]["y"] >= max(by_id[keep]["y"], by_id[old]["y"]) + 3


@pytest.mark.req("REQ-042")
async def test_req042_the_preview_shows_the_result_and_writes_nothing(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, (kept, gone), session_id = await _board(
        db, {**SPEC, "title": "Keep"}, {**SPEC, "title": "Gone"}
    )
    steps = [{"op": "remove", "widget_id": gone["id"]}, ADD]
    await _chat(db, saver, board, session_id, propose_message(steps, board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        response = await http.get(f"/api/approvals/{item['id']}/preview")
        by_session = await http.get(
            f"/api/approvals/{item['id']}/preview", params={"sessionId": session_id}
        )
        approved = await _approve(http, item)
        after = await http.get(f"/api/approvals/{item['id']}/preview")
    async with chat_as(db, VIEWER, idle(db, saver)) as other:
        foreign = await other.get(f"/api/approvals/{item['id']}/preview")

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["hash"], body["status"]) == (item["id"], item["hash"], "pending")
    assert [(w["id"], w["spec"]["title"], w["mark"]) for w in body["widgets"]] == [
        (kept["id"], "Keep", "unchanged"),
        (None, "Proposed hours", "new"),
    ]
    assert body["widgets"][1]["sources"] == ["moco"]
    assert [(w["id"], w["spec"]["title"]) for w in body["removed"]] == [(gone["id"], "Gone")]
    assert by_session.json() == body
    # The result of Apply is the dashboard of the preview.
    applied = [(w["spec"]["title"], w["x"], w["y"]) for w in approved.json()["widgets"]]
    assert applied == [(w["spec"]["title"], w["x"], w["y"]) for w in body["widgets"]]
    assert (after.status_code, foreign.status_code) == (409, 403)


@pytest.mark.req("REQ-042")
async def test_req042_a_preview_request_alone_stores_nothing(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await http.get(f"/api/approvals/{item['id']}/preview")
        unknown = await http.get(f"/api/approvals/{uuid4()}/preview")

    assert unknown.status_code == 404
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.widget_proposal") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize("edit", ["add", "delete"])
async def test_req043_a_dashboard_that_changed_after_the_proposal_is_refused(
    db: str,  # noqa: F811
    edit: str,
) -> None:
    saver = InMemorySaver()
    board, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        if edit == "add":
            await http.post(f"/api/dashboards/{board}/widgets", json=SPEC)
        else:
            await http.delete(f"/api/widgets/{widget['id']}")
        preview = await http.get(f"/api/approvals/{item['id']}/preview")
        response = await _approve(http, item)

    assert (preview.status_code, response.status_code) == (409, 409)
    assert response.json()["detail"] == STALE
    assert "Proposed hours" not in [row[0] for row in _widgets(db)]
    assert _query(db, "SELECT 1 FROM app.audit_event") == []
    assert _query(db, "SELECT 1 FROM app.job") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_another_user_gets_403_and_nothing_is_written(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    async with chat_as(db, VIEWER, idle(db, saver)) as other:
        approve = await _approve(other, item)
        reject = await other.post(f"/api/approvals/{item['id']}/reject")

    assert (approve.status_code, reject.status_code) == (403, 403)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_a_changed_hash_is_rejected(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_tampered_stored_change_set_is_rejected(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
        changed = {
            "dashboard_id": board,
            "new_title": None,
            "steps": [{"op": "add", "spec": {**NEW_SPEC, "title": "Changed"}}],
        }
        _execute(
            db, "UPDATE app.widget_proposal SET changes = CAST(:c AS jsonb)", c=json.dumps(changed)
        )
        response = await _approve(http, item)
    assert response.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_stored_change_set_that_is_not_valid_is_422(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
        _execute(db, "UPDATE app.widget_proposal SET changes = '{\"steps\": []}'")
        response = await _approve(http, item)
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_one_widget_proposal_of_before_can_no_longer_be_approved(
    db: str,  # noqa: F811
) -> None:
    board, _, session_id = await _board(db)
    proposal_id = str(uuid4())
    _execute(
        db,
        "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id, dashboard_id, spec,"
        " spec_hash) SELECT :id, tenant_id, owner_id, :s, id, CAST(:spec AS jsonb), :h"
        " FROM app.dashboard WHERE id = :d",
        id=proposal_id,
        s=session_id,
        d=board,
        spec=json.dumps(NEW_SPEC),
        h="a" * 64,
    )
    async with chat_as(db, OWNER, idle(db, InMemorySaver())) as http:
        response = await http.post(f"/api/approvals/{proposal_id}/approve", json={"hash": "a" * 64})

    assert response.status_code == 409
    assert response.json()["detail"] == OLD_KIND
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_reject_changes_nothing_and_writes_an_audit_row(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        response = await http.post(f"/api/approvals/{item['id']}/reject")
        after = (await http.get("/api/approvals")).json()

    assert response.status_code == 204
    assert after == []
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["rejected"]
    audit = _query(db, "SELECT input_summary FROM app.audit_event")
    assert len(audit) == 1
    assert " rejected" in audit[0][0]


@pytest.mark.req("REQ-055")
async def test_req055_the_audit_row_has_the_request_id_hash_and_dashboard(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _approve(http, item, headers={"X-Request-ID": "req-176"})
    rows = _query(db, "SELECT step_type, tool_name, request_id, input_summary FROM app.audit_event")
    assert len(rows) == 1
    step, tool, request_id, summary = rows[0]
    assert (step, tool, request_id) == ("approval", "propose_changes", "req-176")
    assert f"hash {item['hash']}" in summary
    assert f"dashboard {board}" in summary


@pytest.mark.req("REQ-043")
async def test_req043_unknown_proposal_is_404_with_or_without_the_agent(db: str) -> None:  # noqa: F811
    unknown = "00000000-0000-0000-0000-0000000000aa"
    async with chat_as(db, OWNER, idle(db, InMemorySaver())) as http:
        missing = await http.post(f"/api/approvals/{unknown}/reject")
    async with chat_as(db, OWNER, None) as http:
        off = await http.post(f"/api/approvals/{unknown}/reject")
        listing = await http.get("/api/approvals")
    assert (missing.status_code, off.status_code) == (404, 404)
    assert listing.json() == []


@pytest.mark.req("REQ-043")
async def test_req043_other_tenant_and_missing_csrf_are_refused(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    async with chat_as(db, STRANGER, idle(db, saver), tenant="ew-tec") as other:
        foreign = await other.post(f"/api/approvals/{item['id']}/reject")
    async with chat_as(db, OWNER, None, csrf=False) as bare:
        no_csrf = await bare.post(f"/api/approvals/{item['id']}/reject")
    assert foreign.status_code == 404
    assert no_csrf.status_code == 403
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_two_concurrent_approvals_apply_one_widget(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as first:
        item = await _pending(first)
        async with chat_as(db, OWNER, idle(db, saver)) as second:
            codes = await asyncio.gather(_approve(first, item), _approve(second, item))
    assert sorted(r.status_code for r in codes) == [200, 409]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1
    assert len(_query(db, "SELECT 1 FROM app.audit_event")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_apply_waits_for_an_open_write_and_refuses_the_changed_dashboard(
    db: str,  # noqa: F811
) -> None:
    """Without the hold on the dashboard, Apply reads the widgets before the other write
    commits, passes the check against the preview, and saves a dashboard that the user did
    not see."""
    saver = InMemorySaver()
    _, widget = await _propose_change(db, saver)
    engine = create_engine(db)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        with engine.begin() as other:
            # Another write holds the dashboard, as each widget write of the API does.
            other.execute(text("SELECT 1 FROM app.dashboard FOR NO KEY UPDATE"))
            approval = asyncio.create_task(_approve(http, item))
            await asyncio.sleep(0.5)
            waited = not approval.done()
            other.execute(
                text("UPDATE app.widget SET x = 3 WHERE id = :id"), {"id": UUID(widget["id"])}
            )
        response = await approval
    engine.dispose()

    assert waited
    assert (response.status_code, response.json()["detail"]) == (409, STALE)
    assert _query(db, "SELECT x, spec->>'title' FROM app.widget") == [(3, "Synthetic hours")]
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_approving_a_change_replaces_the_widget_as_ai_approved(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    _, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        response = await _approve(http, item)

    assert item["steps"][0]["widget_id"] == widget["id"]
    assert item["current"][widget["id"]]["title"] == "Synthetic hours"
    assert response.status_code == 200
    (changed,) = response.json()["widgets"]
    assert changed["id"] == widget["id"]
    assert (changed["spec"]["title"], changed["createdBy"]) == ("Proposed hours", "ai_approved")
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_deleting_the_dashboard_removes_its_proposals(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)
        await http.delete(f"/api/dashboards/{dashboard}")
        response = await _approve(http, item)
    assert response.status_code == 404
    assert _query(db, "SELECT 1 FROM app.widget_proposal") == []


@pytest.mark.req("REQ-043")
def test_req043_a_checkpoint_proposal_that_does_not_match_its_hash_is_skipped() -> None:
    changes = ChangeSet.model_validate({"new_title": "Team hours", "steps": [ADD]})
    base = state_hash([])
    proposal = {
        "id": str(uuid4()),
        "user_id": OWNER,
        "changes": changes.model_dump(mode="json"),
        "base": base,
        "hash": changes_hash(changes, base),
    }
    session = uuid4()

    assert parse(session, OWNER, {"proposal": proposal}) is not None
    assert parse(session, VIEWER, {"proposal": proposal}) is None
    assert parse(session, OWNER, {"proposal": {**proposal, "hash": "0" * 64}}) is None
    assert parse(session, OWNER, {"proposal": {**proposal, "hash": None}}) is None
    assert parse(session, OWNER, {"proposal": {**proposal, "base": "1" * 64}}) is None
    assert parse(session, OWNER, {"proposal": {**proposal, "changes": {"steps": []}}}) is None
    assert parse(session, OWNER, {"proposal": {**proposal, "id": "no-uuid"}}) is None
    assert parse(session, OWNER, {"proposal": {"id": proposal["id"]}}) is None


@pytest.mark.req("REQ-043")
async def test_req043_a_deleted_dashboard_hides_the_pending_proposal(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        await _pending(http)
        await http.delete(f"/api/dashboards/{dashboard}")
        listing = (await http.get("/api/approvals")).json()
    assert listing == []


@pytest.mark.req("REQ-043")
async def test_req043_after_an_approved_proposal_and_a_deleted_dashboard_the_list_is_empty(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard = await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _approve(http, item)
        await http.delete(f"/api/dashboards/{dashboard}")
        listing = (await http.get("/api/approvals")).json()
    assert listing == []


@pytest.mark.req("REQ-043")
async def test_req043_the_next_chat_message_works_after_an_approval(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, _, session_id = await _board(db)
    await _chat(db, saver, board, session_id, propose_message([ADD], board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _approve(http, item)
        response = await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "And now?", "dashboardId": board},
        )
    names = [line[7:] for line in response.text.splitlines() if line.startswith("event: ")]
    assert response.status_code == 200
    assert "error" not in names
    assert "token" in names
    assert names[-1] == "done"


def _jobs(db_url: str) -> list[Any]:
    return [tuple(r) for r in _query(db_url, "SELECT kind, lane, dedupe_key, payload FROM app.job")]


@pytest.mark.req("REQ-043")
@pytest.mark.req("REQ-012")
@pytest.mark.parametrize("verb", ["approve", "reject"])
async def test_req043_req012_a_decision_enqueues_one_resume_job_and_a_second_decision_adds_none(
    db: str,  # noqa: F811
    verb: str,
) -> None:
    saver = InMemorySaver()
    await _propose(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        body = {"hash": item["hash"]} if verb == "approve" else None
        first = await http.post(f"/api/approvals/{item['id']}/{verb}", json=body)
        again = await http.post(f"/api/approvals/{item['id']}/{verb}", json=body)

    assert (first.status_code, again.status_code) == (200 if verb == "approve" else 204, 409)
    assert _jobs(db) == [
        (
            "agent.resume",
            "low",
            f"agent.resume:{item['id']}",
            {"proposal_id": item["id"], "user_id": OWNER},
        )
    ]


@pytest.mark.req("REQ-043")
async def test_req043_a_refused_approve_leaves_no_job(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    _, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        await _register(http, item)  # a hash mismatch: refused before the claim
        refused_early = _jobs(db)
        await http.delete(f"/api/widgets/{widget['id']}")
        response = await _approve(http, item)

    assert refused_early == []
    assert response.status_code == 409  # refused after the claim: the savepoint rolled back
    assert _jobs(db) == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


async def _history(http: httpx.AsyncClient, session_id: str) -> list[dict[str, Any]]:
    body = (await http.get(f"/api/chat/sessions/{session_id}")).json()
    messages: list[dict[str, Any]] = body["messages"]
    return messages


@pytest.mark.req("REQ-040")
@pytest.mark.req("REQ-042")
async def test_req040_the_history_shows_the_pending_proposal_in_its_turn(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, _, session_id = await _board(db)
    await _chat(db, saver, board, session_id, propose_message([ADD], board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        messages = await _history(http, session_id)

    assert [(m["role"], m["text"]) for m in messages] == [("user", "Build it"), ("assistant", "")]
    assert messages[1]["proposals"] == [item]
    assert "proposals" not in messages[0]


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize(("decision", "status"), [("approve", "approved"), ("reject", "rejected")])
async def test_req043_the_history_shows_the_decision_and_the_new_dashboard(
    db: str,  # noqa: F811
    decision: str,
    status: str,
) -> None:
    saver = InMemorySaver()
    _, _, session_id = await _board(db)
    await _chat(db, saver, None, session_id, propose_message([ADD]))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        item = await _pending(http)
        body = {"hash": item["hash"]} if decision == "approve" else None
        decided = await http.post(f"/api/approvals/{item['id']}/{decision}", json=body)
        (_, answer) = await _history(http, session_id)

    (card,) = answer["proposals"]
    created = decided.json()["id"] if decision == "approve" else None
    assert decided.is_success
    assert (card["id"], card["status"], card["hash"]) == (item["id"], status, None)
    assert (card["dashboardId"], card["isNewDashboard"]) == (created, True)
    assert (card["dashboardTitle"], card["steps"]) == ("Team hours", item["steps"])
    assert card["current"] == {}


@pytest.mark.req("REQ-042")
async def test_req042_a_new_message_ends_the_proposal_and_the_history_keeps_it(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, _, session_id = await _board(db)
    await _chat(db, saver, board, session_id, propose_message([ADD], board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        await http.post(f"/api/chat/sessions/{session_id}/messages", json={"text": "No, wait"})
        messages = await _history(http, session_id)
        still_open = (await http.get("/api/approvals")).json()

    assert [(m["role"], m["text"]) for m in messages] == [
        ("user", "Build it"),
        ("assistant", ""),
        ("user", "No, wait"),
        ("assistant", "Applied."),
    ]
    (card,) = messages[1]["proposals"]
    assert (card["status"], card["hash"]) == ("ended", None)
    assert (card["dashboardId"], card["dashboardTitle"]) == (board, "Synthetic board")
    assert "proposals" not in messages[3]
    assert still_open == []


@pytest.mark.req("REQ-042")
async def test_req042_a_pending_proposal_of_a_deleted_dashboard_shows_as_ended(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    board, _, session_id = await _board(db)
    await _chat(db, saver, board, session_id, propose_message([ADD], board))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        await http.delete(f"/api/dashboards/{board}")
        (_, answer) = await _history(http, session_id)

    (card,) = answer["proposals"]
    assert (card["status"], card["dashboardId"], card["dashboardTitle"]) == ("ended", None, "")


@pytest.mark.req("REQ-042")
async def test_req042_a_call_that_the_tool_refused_is_no_proposal_in_the_history(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    _, _, session_id = await _board(db)
    await _chat(db, saver, None, session_id, propose_message([ADD], str(uuid4())))
    async with chat_as(db, OWNER, idle(db, saver)) as http:
        messages = await _history(http, session_id)

    assert [(m["role"], m["text"]) for m in messages] == [
        ("user", "Build it"),
        ("assistant", "Done."),
    ]
    assert "proposals" not in messages[1]
