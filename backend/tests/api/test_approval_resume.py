"""Approve or reject -> `agent.resume` job -> worker -> resumed turn, on Postgres (AIAD-312).

The turn runs on a fake model with the Postgres checkpointer as role aiad_app. The job goes
through `queue.claim()` and `process()` with the handler of `make_resume_handler`.
"""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from agent.test_resume import Scripted, messages, model, propose, turns
from aiad.agent import resume
from aiad.agent.checkpointer import open_checkpointer, thread_id
from aiad.agent.guard import CapGuard
from aiad.api.chat import Turn, TurnFactory
from aiad.config import Settings
from aiad.sync import queue
from aiad.sync.worker import process
from aiad.tenancy.context import TenantContext
from api.test_approvals import _pending, _query
from api.test_chat import _create, cap_rows, chat_as  # noqa: F401
from api.test_dashboards import OWNER, T, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url
from sync.conftest import worker_engine  # noqa: F401

pytestmark = pytest.mark.integration


def pg_turns(url: str, scripted: Scripted, *, cap: bool = False) -> TurnFactory:
    """The chat and resume factory: Postgres checkpointer as aiad_app, like the real wiring."""
    conninfo = role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")

    @asynccontextmanager
    async def open_turn(context: TenantContext, **kw: Any) -> AsyncIterator[Turn]:
        app = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
        guard = CapGuard(app)
        check = (lambda: guard.ensure_under_cap(context)) if cap else None
        try:
            async with (
                open_checkpointer(conninfo, context.tenant_id, context.user_id) as saver,
                turns(saver, scripted, cap=check)(context, **kw) as turn,
            ):
                yield turn
        finally:
            await app.dispose()

    return open_turn


@pytest.fixture(autouse=True)
def _wipe(db: str) -> Iterator[None]:  # noqa: F811
    def wipe() -> None:
        engine: Engine = create_engine(db)
        with engine.begin() as conn:
            for table in ("job", "chat_session", "audit_event", "ai_cap"):
                conn.execute(text(f"DELETE FROM app.{table} WHERE tenant_id = :t"), {"t": T})  # noqa: S608
            for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                conn.execute(
                    text(f"DELETE FROM agent.{table} WHERE thread_id LIKE :p"),  # noqa: S608
                    {"p": f"{T}:{OWNER}:%"},
                )
        engine.dispose()

    wipe()
    yield
    wipe()


async def _paused_chat(db_url: str) -> None:
    """The owner has a chat that paused on a proposal; the proposal is pending."""
    async with chat_as(db_url, OWNER, None) as http:
        board = (await http.post("/api/dashboards", json={"title": "Synthetic board"})).json()
        session_id = await _create(http)
    async with chat_as(db_url, OWNER, pg_turns(db_url, model(propose("p1")))) as http:
        await http.post(
            f"/api/chat/sessions/{session_id}/messages",
            json={"text": "Add it", "dashboardId": board["id"]},
        )


async def _decide(db_url: str, verb: str) -> None:
    # A factory is needed: without one the approvals list is empty.
    async with chat_as(db_url, OWNER, pg_turns(db_url, model(AIMessage("unused")))) as http:
        item = await _pending(http)
        body = {"specHash": item["specHash"]} if verb == "approve" else None
        await http.post(f"/api/approvals/{item['id']}/{verb}", json=body)


async def _run_job(db_url: str, worker: AsyncEngine, scripted: Scripted, cap: bool = False) -> None:
    app = create_async_engine(role_url(db_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    handler = resume.make_resume_handler(
        app,
        Settings(aiad_env="dev", ai_answer_timeout_seconds=10),
        turn_factory=pg_turns(db_url, scripted, cap=cap),
    )
    owner = create_engine(db_url)
    with owner.begin() as conn:
        conn.execute(text("DELETE FROM app.job WHERE kind <> 'agent.resume'"))
    owner.dispose()
    job = await queue.claim(worker, "w1", ("high", "low"), timedelta(minutes=5))
    assert job is not None
    await process(worker, {resume.KIND: handler}, job, timedelta(minutes=5))
    await app.dispose()


def _jobs(db_url: str) -> list[Any]:
    # Other kinds (a new widget queues a link suggestion) are not under test.
    sql = "SELECT kind, lane, dedupe_key, payload, status FROM app.job WHERE kind = 'agent.resume'"
    return [tuple(r) for r in _query(db_url, sql)]


def _counts(db_url: str) -> tuple[int, int]:
    widgets = len(_query(db_url, "SELECT 1 FROM app.widget"))
    decisions = len(_query(db_url, "SELECT 1 FROM app.audit_event WHERE step_type = 'approval'"))
    return widgets, decisions


@pytest.mark.req("REQ-043")
@pytest.mark.req("REQ-067")
async def test_req043_req067_approve_then_the_job_resumes_the_turn_and_writes_no_widget(
    db: str,  # noqa: F811
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    await _paused_chat(db)
    await _decide(db, "approve")
    (kind, lane, key, payload, status) = _jobs(db)[0]
    proposal_id = _query(db, "SELECT id::text FROM app.widget_proposal")[0][0]
    assert (kind, lane, key, status) == (
        "agent.resume",
        "low",
        f"agent.resume:{proposal_id}",
        "queued",
    )
    assert payload == {"proposal_id": proposal_id, "user_id": OWNER}
    before = _counts(db)

    after = model(AIMessage("Done."))
    await _run_job(db, worker_engine, after)

    assert [j[4] for j in _jobs(db)] == ["done"]
    assert after.calls == 1
    assert _counts(db) == before == (1, 1)
    session_id = _query(db, "SELECT id::text FROM app.chat_session")[0][0]
    conninfo = role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")
    async with open_checkpointer(conninfo, T, OWNER) as saver:
        thread = await messages(saver, thread_id(T, OWNER, session_id))
    assert isinstance(thread[-1], AIMessage) and thread[-1].content == "Done."


@pytest.mark.req("REQ-012")
@pytest.mark.req("REQ-043")
async def test_req012_req043_a_reject_enqueues_one_job_and_it_ends_done(
    db: str,  # noqa: F811
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    await _paused_chat(db)
    await _decide(db, "reject")
    assert [(j[0], j[1]) for j in _jobs(db)] == [("agent.resume", "low")]

    await _run_job(db, worker_engine, model(AIMessage("Understood.")))

    assert [j[4] for j in _jobs(db)] == ["done"]
    assert _counts(db) == (0, 1)


@pytest.mark.req("REQ-081")
@pytest.mark.req("REQ-060")
async def test_req081_req060_a_tenant_at_its_cap_gets_no_provider_call_and_the_job_ends_done(
    db: str,  # noqa: F811
    worker_engine: AsyncEngine,  # noqa: F811
    cap_rows: Any,  # noqa: F811
) -> None:
    await _paused_chat(db)
    await _decide(db, "approve")
    cap_rows(1000, 1000)

    never = model(AIMessage("never"))
    await _run_job(db, worker_engine, never, cap=True)

    assert never.calls == 0
    assert [j[4] for j in _jobs(db)] == ["done"]
