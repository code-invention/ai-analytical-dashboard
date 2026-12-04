"""Widget approvals on a migrated database (REQ-043, REQ-055): apply after a matching approval."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, text

from agent.test_graph import FakeModel, get_metric, model
from aiad.agent.checkpointer import thread_id
from aiad.agent.graph import build_graph
from aiad.agent.guard import CapGuard, CapReachedError
from aiad.agent.tools.propose_widget import make_propose_widget
from aiad.api.approvals import _parse
from aiad.api.chat import Turn, TurnFactory
from aiad.dashboards.spec import WidgetSpec
from aiad.tenancy.context import TenantContext
from api.test_chat import _create, chat_as
from api.test_dashboards import OWNER, SPEC, STRANGER, VIEWER, T, db  # noqa: F401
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


async def _propose(db_url: str, saver: InMemorySaver, spec: dict[str, Any]) -> tuple[str, str]:
    """Owner has a dashboard and a chat that paused on a proposal; returns (dashboard, session)."""
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        session_id = await _create(http)
    turns = factory(saver, propose_message(spec), AIMessage("Done."))
    async with chat_as(db_url, OWNER, turns) as http:
        await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "Add it", "dashboardId": board["id"]},
        )
    return board["id"], session_id


def resumed(saver: InMemorySaver, *_: Any) -> TurnFactory:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
    async with chat_as(db, VIEWER, resumed(saver)) as other:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    assert await _tool_status(saver, session_id) == "approved"
    rows = _query(db, "SELECT status, approver_id::text FROM app.widget_proposal")
    assert [tuple(r) for r in rows] == [("approved", OWNER)]
    audit = _query(db, "SELECT step_type, user_id, status FROM app.audit_event")
    assert [tuple(r) for r in audit] == [("approval", OWNER, "ok")]
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_another_user_gets_403_and_nothing_is_written(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
    async with chat_as(db, VIEWER, resumed(saver)) as other:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
async def test_req055_approve_and_reject_each_write_one_audit_row(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
    async with chat_as(db, STRANGER, resumed(saver), tenant="ew-tec") as other:
        foreign = await other.post(f"/api/approvals/{item['id']}/reject")
    async with chat_as(db, OWNER, None, csrf=False) as bare:
        no_csrf = await bare.post(f"/api/approvals/{item['id']}/reject")
    assert foreign.status_code == 404
    assert no_csrf.status_code == 403
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["pending"]


@pytest.mark.req("REQ-043")
async def test_req043_two_concurrent_approvals_apply_one_widget(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as first:
        item = await _pending(first)
        body = {"specHash": item["specHash"]}
        async with chat_as(db, OWNER, resumed(saver)) as second:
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
    turns = factory(saver, propose_message(NEW_SPEC, widget["id"]), AIMessage("Done."))
    async with chat_as(db_url, OWNER, turns) as http:
        await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "Rename", "dashboardId": board["id"]},
        )
    return board["id"], widget


@pytest.mark.req("REQ-043")
async def test_req043_approving_a_change_replaces_the_widget_as_ai_approved(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    board, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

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
    board, widget = await _propose_change(db, saver)
    async with chat_as(db, OWNER, resumed(saver)) as http:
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
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
        response = await http.post(
            f"/api/approvals/{item['id']}/approve",
            json={"specHash": item["specHash"], "dashboardId": OTHER_ID},
        )
    assert response.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []


@asynccontextmanager
async def _failing(_: Any, **__: Any) -> AsyncIterator[Turn]:
    raise RuntimeError("model down")
    yield  # pragma: no cover


class _Boom(FakeModel):
    async def _agenerate(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("model down")


def _broken_model(saver: InMemorySaver) -> TurnFactory:
    @asynccontextmanager
    async def open_turn(_: Any, *, dashboard_id: UUID | None = None) -> AsyncIterator[Turn]:
        tool = make_propose_widget(
            user_id=OWNER, dashboard_id=str(dashboard_id), load_current=_current
        )
        yield Turn(build_graph(_Boom(script=[], seen=[]), [tool], saver))

    return open_turn


async def _tool_status(saver: InMemorySaver, session_id: str) -> str | None:
    """The status that the resumed propose_widget call returned to the model."""
    async with factory(saver, AIMessage("x"))(TenantContext(T, OWNER, ("management",))) as turn:
        config: Any = {"configurable": {"thread_id": thread_id(T, OWNER, session_id)}}
        state = await turn.graph.aget_state(config)
    for message in state.values["messages"]:
        if isinstance(message, ToolMessage) and message.name == "propose_widget":
            body = str(message.content)  # the result is wrapped in a data tag
            status = json.loads(body[body.index("{") : body.rindex("}") + 1]).get("status")
            return str(status)
    return None


async def _unfinished(saver: InMemorySaver, dashboard: str, session_id: str) -> bool:
    async with factory(saver, AIMessage("x"))(TenantContext(T, OWNER, ("management",))) as turn:
        config: Any = {"configurable": {"thread_id": thread_id(T, OWNER, session_id)}}
        return bool((await turn.graph.aget_state(config)).next)


def _age_decisions(db_url: str) -> None:
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app.widget_proposal SET decided_at = now() - interval '5 min'"))
    engine.dispose()


@pytest.mark.req("REQ-043")
async def test_req043_a_model_failure_after_the_decision_keeps_it_and_a_retry_finishes(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard, session_id = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
    async with chat_as(db, OWNER, _broken_model(saver)) as http:
        response = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

    assert response.status_code == 200
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["approved"]
    assert len(_query(db, "SELECT 1 FROM app.audit_event")) == 1
    assert await _unfinished(saver, dashboard, session_id)

    async with chat_as(db, OWNER, resumed(saver)) as http:
        await http.get("/api/approvals")
        assert await _unfinished(saver, dashboard, session_id)  # inside the grace period
        _age_decisions(db)
        await http.get("/api/approvals")
        history = (await http.get(f"/api/chat/sessions/{session_id}")).json()

    assert not await _unfinished(saver, dashboard, session_id)
    assert history["messages"][-1]["text"] == "Applied."
    assert await _tool_status(saver, session_id) == "approved"
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1
    assert len(_query(db, "SELECT 1 FROM app.audit_event")) == 1


@pytest.mark.req("REQ-043")
async def test_req043_a_rejected_proposal_stays_rejected_when_the_resume_is_retried(
    db: str,  # noqa: F811
) -> None:
    saver = InMemorySaver()
    dashboard, session_id = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
    async with chat_as(db, OWNER, _failing) as http:
        response = await http.post(f"/api/approvals/{item['id']}/reject")
    assert response.status_code == 204
    assert await _unfinished(saver, dashboard, session_id)

    _age_decisions(db)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        await http.get("/api/approvals")
        again = await http.post(
            f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
        )

    assert not await _unfinished(saver, dashboard, session_id)
    assert await _tool_status(saver, session_id) == "rejected"
    assert again.status_code == 409
    assert _query(db, "SELECT 1 FROM app.widget") == []
    assert [r[0] for r in _query(db, "SELECT status FROM app.widget_proposal")] == ["rejected"]


@pytest.mark.req("REQ-055")
async def test_req055_the_audit_row_carries_the_request_id(db: str) -> None:  # noqa: F811
    saver = InMemorySaver()
    dashboard, _ = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)
        await http.post(
            f"/api/approvals/{item['id']}/approve",
            json={"specHash": item["specHash"]},
            headers={"X-Request-ID": "req-176"},
        )
    assert _query(db, "SELECT request_id FROM app.audit_event")[0][0] == "req-176"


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
async def test_req043_at_the_cost_cap_the_decision_commits_and_the_get_retry_resumes(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saver = InMemorySaver()
    dashboard, session_id = await _propose(db, saver, NEW_SPEC)
    async with chat_as(db, OWNER, resumed(saver)) as http:
        item = await _pending(http)

    async def capped(self: CapGuard, context: Any) -> Any:
        raise CapReachedError("cap reached")

    # No resume runs in the approve request, as after a restart between commit and resume.
    with monkeypatch.context() as patch:
        patch.setattr(CapGuard, "ensure_under_cap", capped)
        async with chat_as(db, OWNER, resumed(saver)) as http:
            response = await http.post(
                f"/api/approvals/{item['id']}/approve", json={"specHash": item["specHash"]}
            )
            _age_decisions(db)
            await http.get("/api/approvals")
    assert response.status_code == 200
    assert await _unfinished(saver, dashboard, session_id)
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1

    async with chat_as(db, OWNER, resumed(saver)) as http:
        await http.get("/api/approvals")

    assert not await _unfinished(saver, dashboard, session_id)
    assert await _tool_status(saver, session_id) == "approved"
    assert len(_query(db, "SELECT 1 FROM app.widget")) == 1
    audit = _query(db, "SELECT input_summary FROM app.audit_event")
    assert len(audit) == 1
    widget_id = _query(db, "SELECT id::text FROM app.widget")[0][0]
    assert f"widget {widget_id}" in audit[0][0]
    assert f"spec {item['specHash']}" in audit[0][0]
