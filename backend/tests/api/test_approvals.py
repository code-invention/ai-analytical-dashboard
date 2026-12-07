"""Widget approvals on a migrated database (REQ-043, REQ-055): apply after a matching approval."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, text

from agent.test_graph import get_metric, model
from aiad.agent.graph import build_graph
from aiad.agent.tools.propose_widget import make_propose_widget
from aiad.api.approvals import _parse
from aiad.api.chat import Turn, TurnFactory
from aiad.dashboards.spec import WidgetSpec
from api.test_chat import _create, chat_as
from api.test_dashboards import OWNER, SPEC, STRANGER, VIEWER, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.integration

NEW_SPEC: dict[str, Any] = {**SPEC, "title": "Proposed hours"}
OTHER_ID = "00000000-0000-0000-0000-0000000000bb"


async def _current(_: str) -> dict[str, Any] | None:
    return SPEC


def propose_message(spec: dict[str, Any], target: str | None = None) -> AIMessage:
    args: dict[str, Any] = {"spec": spec, **({"target_widget_id": target} if target else {})}
    return AIMessage("", tool_calls=[{"name": "propose_widget", "args": args, "id": "call-1"}])


def factory(saver: InMemorySaver, *script: AIMessage) -> TurnFactory:
    """Like the real factory: propose_widget is bound only when a dashboard_id is given."""

    @asynccontextmanager
    async def open_turn(context: Any, *, dashboard_id: UUID | None = None) -> AsyncIterator[Turn]:
        tools = [get_metric]
        if dashboard_id is not None:
            tool = make_propose_widget(
                user_id=context.user_id, dashboard_id=str(dashboard_id), load_current=_current
            )
            tools.append(tool)
        yield Turn(build_graph(model(*script), tools, saver))

    return open_turn


async def _chat(db_url: str, saver: InMemorySaver, board: str, session_id: str, spec: Any) -> None:
    turns = factory(saver, spec, AIMessage("Done."))
    async with chat_as(db_url, OWNER, turns) as http:
        await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "Add it", "dashboardId": board},
        )


async def _propose(db_url: str, saver: InMemorySaver, spec: dict[str, Any]) -> str:
    """Owner has a dashboard and a chat that paused on a proposal; returns the dashboard ID."""
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        session_id = await _create(http)
    await _chat(db_url, saver, board["id"], session_id, propose_message(spec))
    return str(board["id"])


def idle(saver: InMemorySaver) -> TurnFactory:
    return factory(saver, AIMessage("Applied."))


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


async def _register(http: httpx.AsyncClient, item: dict[str, Any]) -> None:
    """A wrong-hash approve stores the proposal (and changes nothing else)."""
    response = await http.post(f"/api/approvals/{item['id']}/approve", json={"specHash": "0" * 64})
    assert response.status_code == 409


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
    dashboard = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await http.get("/api/approvals")
    async with chat_as(db, VIEWER, idle(saver)) as other:
        others = (await other.get("/api/approvals")).json()

    assert item["status"] == "pending"
    assert item["dashboardId"] == dashboard
    assert item["targetWidgetId"] is None
    assert item["proposed"]["title"] == "Proposed hours"
    assert item["current"] is None
    assert others == []
    assert _query(db, "SELECT 1 FROM app.widget_proposal") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
async def test_req043_approve_applies_the_widget_and_audits(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
        again = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
        after = (await http.get("/api/approvals")).json()

    assert response.status_code == 200
    assert response.json()["spec"]["title"] == "Proposed hours"
    assert response.json()["createdBy"] == "ai_approved"
    assert again.status_code == 409
    assert after == []
    rows = _query(db, "SELECT status, approver_id::text FROM app.widget_proposal")
    assert [tuple(r) for r in rows] == [("approved", OWNER)]
    audit = _query(db, "SELECT step_type, user_id, status FROM app.audit_event")
    assert [tuple(r) for r in audit] == [("approval", OWNER, "ok")]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_another_user_gets_403_and_nothing_is_written(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    async with chat_as(db, VIEWER, idle(saver)) as other:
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
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []


@pytest.mark.req("REQ-043")
async def test_req043_a_tampered_stored_spec_is_rejected(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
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
async def test_req043_a_stored_spec_that_is_not_valid_is_422(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
        engine = create_engine(db)
        with engine.begin() as conn:
            conn.execute(text('UPDATE app.widget_proposal SET spec = \'{"type": "pie"}\''))
        engine.dispose()
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_reject_changes_nothing_and_writes_an_audit_row(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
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
async def test_req055_the_audit_row_has_the_request_id_hash_and_widget(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await http.post(
            f"/api/approvals/{item['id']}/approve",
            json={"specHash": item["specHash"]},
            headers={"X-Request-ID": "req-176"},
        )
    rows = _query(db, "SELECT step_type, tool_name, request_id, input_summary FROM app.audit_event")
    assert len(rows) == 1
    step, tool, request_id, summary = rows[0]
    widget_id = _query(db, "SELECT id::text FROM app.widget")[0][0]
    assert (step, tool, request_id) == ("approval", "propose_widget", "req-176")
    assert f"spec {item['specHash']}" in summary
    assert f"widget {widget_id}" in summary


@pytest.mark.req("REQ-043")
async def test_req043_unknown_proposal_is_404_with_or_without_the_agent(db: str) -> None:  # noqa: F811
    unknown = "00000000-0000-0000-0000-0000000000aa"
    async with chat_as(db, OWNER, idle(InMemorySaver())) as http:
        missing = await http.post(f"/api/approvals/{unknown}/reject")
    async with chat_as(db, OWNER, None) as http:
        off = await http.post(f"/api/approvals/{unknown}/reject")
        listing = await http.get("/api/approvals")
    assert (missing.status_code, off.status_code) == (404, 404)
    assert listing.json() == []


@pytest.mark.req("REQ-043")
async def test_req043_other_tenant_and_missing_csrf_are_refused(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
    async with chat_as(db, STRANGER, idle(saver), tenant="ew-tec") as other:
        foreign = await other.post(f"/api/approvals/{item['id']}/reject")
    async with chat_as(db, OWNER, None, csrf=False) as bare:
        no_csrf = await bare.post(f"/api/approvals/{item['id']}/reject")
    assert foreign.status_code == 404
    assert no_csrf.status_code == 403
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_two_concurrent_approvals_apply_one_widget(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as first:
        item = await _pending(first)
        body = {"specHash": item["specHash"]}
        async with chat_as(db, OWNER, idle(saver)) as second:
            codes = await asyncio.gather(
                first.post(f"/api/approvals/{item['id']}/approve", json=body),
                second.post(f"/api/approvals/{item['id']}/approve", json=body),
            )
    assert sorted(r.status_code for r in codes) == [200, 409]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1
    assert len(_query(db, "SELECT 1 FROM app.audit_event")) == 1


async def _propose_change(db_url: str, saver: InMemorySaver) -> tuple[str, dict[str, Any]]:
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        widget = (await http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC)).json()
        session_id = await _create(http)
    await _chat(db_url, saver, board["id"], session_id, propose_message(NEW_SPEC, widget["id"]))
    return board["id"], widget


@pytest.mark.req("REQ-043")
async def test_req043_approving_a_change_replaces_the_widget_as_ai_approved(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    _, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

    assert item["targetWidgetId"] == widget["id"]
    assert item["current"]["title"] == "Synthetic hours"
    assert response.status_code == 200
    assert response.json()["id"] == widget["id"]
    assert response.json()["spec"]["title"] == "Proposed hours"
    assert response.json()["createdBy"] == "ai_approved"
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_a_change_to_a_deleted_widget_is_404_and_stays_pending(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    _, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await http.delete(f"/api/widgets/{widget['id']}")
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

    assert response.status_code == 404
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert _query(db, "SELECT 1 FROM app.audit_event") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_a_dashboard_id_that_differs_from_the_proposal_is_409(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve",
            json={"specHash": item["specHash"], "dashboardId": OTHER_ID},
        )
    assert response.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []


@pytest.mark.req("REQ-043")
async def test_req043_deleting_the_dashboard_removes_its_proposals(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)
        await http.delete(f"/api/dashboards/{dashboard}")
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )
    assert response.status_code == 404
    assert _query(db, "SELECT 1 FROM app.widget_proposal") == []


@pytest.mark.req("REQ-043")
def test_req043_a_checkpoint_proposal_with_a_wrong_hash_is_skipped() -> None:
    proposal = {
        "id": str(uuid4()),
        "user_id": OWNER,
        "dashboard_id": str(uuid4()),
        "spec": NEW_SPEC,
        "spec_hash": "0" * 64,
    }
    assert _parse(uuid4(), OWNER, {"proposal": proposal}) is None
    assert _parse(uuid4(), OWNER, {"proposal": {**proposal, "spec_hash": None}}) is None


@pytest.mark.req("REQ-043")
async def test_req043_a_deleted_dashboard_hides_the_pending_proposal(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        await _pending(http)
        await http.delete(f"/api/dashboards/{dashboard}")
        listing = (await http.get("/api/approvals")).json()
    assert listing == []


@pytest.mark.req("REQ-043")
async def test_req043_after_an_approved_proposal_and_a_deleted_dashboard_the_list_is_empty(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await http.post(f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]})
        await http.delete(f"/api/dashboards/{dashboard}")
        listing = (await http.get("/api/approvals")).json()
    assert listing == []


@pytest.mark.req("REQ-043")
async def test_req043_the_next_chat_message_works_after_an_approval(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    async with chat_as(db, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        session_id = await _create(http)
    await _chat(db, saver, board["id"], session_id, propose_message(NEW_SPEC))
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await http.post(f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]})
        response = await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "And now?", "dashboardId": board["id"]},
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
    await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        body = {"specHash": item["specHash"]} if verb == "approve" else None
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
    async with chat_as(db, OWNER, idle(saver)) as http:
        item = await _pending(http)
        await _register(http, item)  # a hash mismatch: refused before the claim
        refused_early = _jobs(db)
        await http.delete(f"/api/widgets/{widget['id']}")
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

    assert refused_early == []
    assert response.status_code == 404  # refused after the claim: the savepoint rolled back
    assert _jobs(db) == []
