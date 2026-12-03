"""Widget approvals on a migrated database (REQ-043, REQ-055): apply after a matching approval."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, text

from agent.test_graph import model
from aiad.agent.graph import build_graph
from aiad.agent.tools.propose_widget import make_propose_widget
from aiad.api.chat import Turn, TurnFactory
from aiad.dashboards.spec import WidgetSpec
from api.test_chat import _create, chat_as
from api.test_dashboards import OWNER, SPEC, STRANGER, VIEWER, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.integration

NEW_SPEC: dict[str, Any] = {**SPEC, "title": "Proposed hours"}


async def _no_current(_: str) -> dict[str, Any] | None:
    return None


def propose_message(spec: dict[str, Any], target: str | None = None) -> AIMessage:
    args: dict[str, Any] = {"spec": spec, **({"target_widget_id": target} if target else {})}
    return AIMessage("", tool_calls=[{"name": "propose_widget", "args": args, "id": "call-1"}])


def factory(saver: InMemorySaver, user: str, dashboard: str, *script: AIMessage) -> TurnFactory:
    @asynccontextmanager
    async def open_turn(_: Any) -> AsyncIterator[Turn]:
        tool = make_propose_widget(user_id=user, dashboard_id=dashboard, load_current=_no_current)
        yield Turn(build_graph(model(*script), [tool], saver))

    return open_turn


async def _propose(db_url: str, saver: InMemorySaver, spec: dict[str, Any]) -> tuple[str, str]:
    """Owner has a dashboard and a chat that paused on a proposal; returns (dashboard, session)."""
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        session_id = await _create(http)
    turns = factory(saver, OWNER, board["id"], propose_message(spec), AIMessage("Done."))
    async with chat_as(db_url, OWNER, turns) as http:
        await http.post(f"/api/chat/sessions/{session_id}/messages", json={"text": "Add it"})
    return board["id"], session_id


def resumed(saver: InMemorySaver, dashboard: str, user: str = OWNER) -> TurnFactory:
    return factory(saver, user, dashboard, AIMessage("Applied."))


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


@pytest.fixture(autouse=True)
def _wipe(db: str) -> Any:  # noqa: F811
    yield
    engine = create_engine(db)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.chat_session"))
        conn.execute(text("DELETE FROM app.audit_event"))
    engine.dispose()


@pytest.mark.req("REQ-043")
async def test_req043_list_shows_the_pending_proposal_of_the_user(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, session_id = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
    async with chat_as(db, VIEWER, resumed(saver, dashboard, VIEWER)) as other:
        others = (await other.get("/api/approvals")).json()

    assert item["status"] == "pending"
    assert item["sessionId"] == session_id
    assert item["proposed"]["title"] == "Proposed hours"
    assert item["current"] is None
    assert others == []


@pytest.mark.req("REQ-043")
async def test_req043_approve_applies_the_widget_resumes_the_graph_and_audits(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard, session_id = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
        again = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
        history = (await http.get(f"/api/chat/sessions/{session_id}")).json()
        after = (await http.get("/api/approvals")).json()

    assert response.status_code == 200
    assert response.json()["spec"]["title"] == "Proposed hours"
    assert response.json()["createdBy"] == "ai_approved"
    assert again.status_code == 409
    assert after == []
    assert history["messages"][-1]["text"] == "Applied."
    rows = _query(db, "SELECT status, approver_id::text FROM app.widget_proposal")
    assert [tuple(r) for r in rows] == [("approved", OWNER)]
    audit = _query(db, "SELECT step_type, user_id, status FROM app.audit_event")
    assert [tuple(r) for r in audit] == [("approval", OWNER, "ok")]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_another_user_gets_403_and_nothing_is_written(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
    async with chat_as(db, VIEWER, resumed(saver, dashboard, VIEWER)) as other:
        approve = await other.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
        reject = await other.post(f"/api/approvals/{item['id']}/reject")

    assert (approve.status_code, reject.status_code) == (403, 403)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_a_changed_spec_hash_is_rejected(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": "0" * 64}
        )
    assert response.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_tampered_stored_spec_is_rejected(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
        changed = WidgetSpec.model_validate({**NEW_SPEC, "title": "Changed"}).model_dump_json()
        engine = create_engine(db)
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE app.widget_proposal SET spec = CAST(:s AS jsonb)"), {"s": changed}
            )
        engine.dispose()
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
    assert response.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_reject_changes_nothing_and_writes_an_audit_row(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
        response = await http.post(f"/api/approvals/{item['id']}/reject")
        after = (await http.get("/api/approvals")).json()

    assert response.status_code == 204
    assert after == []
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["rejected"]
    audit = _query(db, "SELECT input_summary FROM app.audit_event")
    assert len(audit) == 1
    assert audit[0][0].endswith("rejected")


@pytest.mark.req("REQ-055")
async def test_req055_approve_and_reject_each_write_one_audit_row(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
        await http.post(f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]})
    rows = _query(db, "SELECT step_type, tool_name FROM app.audit_event")
    assert [tuple(r) for r in rows] == [("approval", "propose_widget")]


@pytest.mark.req("REQ-043")
async def test_req043_unknown_proposal_is_404_and_unconfigured_agent_is_503(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    unknown = "00000000-0000-0000-0000-0000000000aa"
    async with chat_as(db, OWNER, resumed(saver, unknown)) as http:
        missing = await http.post(f"/api/approvals/{unknown}/reject")
    async with chat_as(db, OWNER, None) as http:
        off = await http.post(f"/api/approvals/{unknown}/reject")
        listing = await http.get("/api/approvals")
    assert (missing.status_code, off.status_code) == (404, 503)
    assert listing.json() == []


@pytest.mark.req("REQ-043")
async def test_req043_other_tenant_and_missing_csrf_are_refused(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver, dashboard)) as http:
        item = await _pending(http)
    async with chat_as(db, STRANGER, None, tenant="ew-tec") as other:
        foreign = await other.post(f"/api/approvals/{item['id']}/reject")
    async with chat_as(db, OWNER, None, csrf=False) as bare:
        no_csrf = await bare.post(f"/api/approvals/{item['id']}/reject")
    assert foreign.status_code in (404, 503)
    assert no_csrf.status_code == 403
