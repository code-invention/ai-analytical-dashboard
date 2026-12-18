"""The agent.resume job handler (AIAD-309): resume the paused turn of a decided proposal.

Most tests run offline: the proposal and role reads and the thread lock are patched, the graph
runs on an in-memory saver. The tests marked `integration` run on Postgres as role aiad_app.
"""

import asyncio
import contextlib
import json
import uuid
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from contextlib import asynccontextmanager
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast

import pytest
import structlog.testing
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

import aiad.agent.resume as resume
from aiad.agent.checkpointer import open_checkpointer, thread_id
from aiad.agent.graph import build_graph, turn_config
from aiad.agent.guard import CapReachedError
from aiad.agent.thread_lock import ThreadBusyError, thread_lock
from aiad.agent.tools.live_lookup import JIRA_TOOL, REMOVED
from aiad.agent.tools.propose_changes import ONE_PER_TURN, make_propose_changes
from aiad.api.chat import Turn
from aiad.audit.callback import AuditCallback
from aiad.audit.writer import AuditWriter
from aiad.config import Settings
from aiad.sync.queue import Job, claim
from aiad.sync.worker import ALL_LANES, process
from aiad.tenancy.context import TenantContext
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

TENANT, OTHER_TENANT = "resume-t", "resume-o"
USER, STRANGER, FOREIGN = (str(uuid.UUID(int=n)) for n in (0x501, 0x502, 0x503))
SESSION, BOARD = (str(uuid.UUID(int=n)) for n in (0x601, 0x701))
SPEC = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Synthetic hours",
    "query": {"metric": "hours"},
    "layout": {"w": 4, "h": 3},
}
THREAD = thread_id(TENANT, USER, SESSION)


class ModelDownError(Exception): ...


class Scripted(BaseChatModel):
    """Plays the script in order and keeps the tool call IDs. The first `failures` calls raise;
    the first `slow` calls wait 5 s."""

    script: list[AIMessage]
    failures: int = 0
    fail_from: int = 0  # when set, every call after the first `fail_from` raises
    slow: int = 0
    seen: list[list[BaseMessage]] = []
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "Scripted":
        return self

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls += 1
        if self.calls <= self.failures or (self.fail_from and self.calls > self.fail_from):
            raise ModelDownError
        if self.calls <= self.slow:
            await asyncio.sleep(5)
        self.seen.append(list(messages))
        reply = self.script[min(len(self.seen) - 1, len(self.script) - 1)]
        return ChatResult(
            generations=[ChatGeneration(message=reply.model_copy(update={"id": None}))]
        )

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:
        raise NotImplementedError


def model(*script: AIMessage, **kw: Any) -> Scripted:
    return Scripted(script=list(script), seen=[], **kw)


def propose(*ids: str) -> AIMessage:
    calls = [
        {
            "name": "propose_changes",
            "args": {
                "new_title": f"Board {i}",
                "steps": [{"op": "add", "spec": {**SPEC, "title": f"Hours {i}"}}],
            },
            "id": i,
        }
        for i in ids
    ]
    return AIMessage("", tool_calls=calls)


@tool(JIRA_TOOL)
def lookup(issue_key: str) -> str:
    """Return a synthetic issue."""
    return f"issue {issue_key}: synthetic text"


async def _none(_: Any) -> None:
    return None


async def _undecided(_: Any) -> bool:
    return False


async def _no_problem(_sql: str, _kind: str) -> None:
    return None


def turns(
    saver: Any, scripted: Scripted, *, cap: Callable[[], Any] | None = None, callbacks: Any = ()
) -> Any:
    """Like the real factory: propose_changes is always bound; the scripts add new dashboards."""

    @asynccontextmanager
    async def open_turn(
        context: TenantContext, *, dashboard_id: Any = None, cap_each_model_call: bool = False
    ) -> AsyncIterator[Turn]:
        tools = [
            lookup,
            make_propose_changes(
                user_id=context.user_id,
                load_board=_none,
                is_decided=_undecided,
                sql_problem=_no_problem,
            ),
        ]
        before = cap if cap_each_model_call else None
        yield Turn(build_graph(scripted, tools, saver, before_model=before), tuple(callbacks))

    return open_turn


async def run_turn(
    saver: Any, scripted: Scripted, text_in: str, thread: str = THREAD, dashboard: Any = BOARD
) -> Any:
    async with (
        turns(saver, scripted)(
            TenantContext(TENANT, USER, ("management",)), dashboard_id=dashboard
        ) as turn,
        turn_config(thread, ()) as config,
    ):
        return await turn.graph.ainvoke({"messages": [HumanMessage(text_in)]}, config)


async def pending_proposals(saver: Any, thread: str = THREAD) -> list[dict[str, Any]]:
    graph = build_graph(model(AIMessage("x")), [lookup], saver)
    state = await graph.aget_state({"configurable": {"thread_id": thread}})
    return [i.value["proposal"] for i in state.interrupts]


async def messages(saver: Any, thread: str = THREAD) -> list[BaseMessage]:
    graph = build_graph(model(AIMessage("x")), [lookup], saver)
    state = await graph.aget_state({"configurable": {"thread_id": thread}})
    return list(state.values["messages"])


def decided(proposal: dict[str, Any], status: str = "approved", **kw: Any) -> SimpleNamespace:
    fields: dict[str, Any] = {
        "id": uuid.UUID(proposal["id"]),
        "session_id": uuid.UUID(SESSION),
        "user_id": uuid.UUID(USER),
        "dashboard_id": uuid.UUID(BOARD),
        "changes": proposal["changes"],
        "base_hash": proposal["base"],
        "spec_hash": proposal["hash"],
        "status": status,
    }
    return SimpleNamespace(**{**fields, **kw})


def job(proposal_id: str, user: str = USER, **payload: Any) -> Job:
    body = {"proposal_id": proposal_id, "user_id": user, **payload}
    return Job(uuid.uuid4(), TENANT, "low", resume.KIND, body, 1, 5, "w1")


def settings(**kw: Any) -> Settings:
    return Settings(aiad_env="dev", ai_answer_timeout_seconds=1, **kw)


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Patches the DB reads and the lock; `world.row` and `world.roles` set what they return."""
    world = SimpleNamespace(row=None, roles=("management",), waits=[])

    async def roles(*_: Any) -> Any:
        return world.roles

    async def proposal(*_: Any) -> Any:
        return world.row

    @asynccontextmanager
    async def lock(_engine: Any, _thread: str, *, wait_seconds: float) -> AsyncIterator[None]:
        world.waits.append(wait_seconds)
        yield

    monkeypatch.setattr(resume, "_roles", roles)
    monkeypatch.setattr(resume, "_proposal", proposal)
    monkeypatch.setattr(resume, "thread_lock", lock)
    return world


async def run(saver: Any, scripted: Scripted, proposal: dict[str, Any], **kw: Any) -> None:
    handler = resume.make_resume_handler(
        cast(AsyncEngine, None),
        settings(),
        turn_factory=turns(saver, scripted, **kw),
    )
    await handler(None, job(proposal["id"]))  # type: ignore[arg-type]


def tool_results(msgs: list[BaseMessage], call_id: str) -> list[str]:
    return [
        str(m.content) for m in msgs if isinstance(m, ToolMessage) and m.tool_call_id == call_id
    ]


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize("status", ["approved", "rejected"])
async def test_req043_resume_gives_the_decision_to_the_interrupt_and_runs_the_model(
    offline: SimpleNamespace, status: str
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal, status)
    after = model(AIMessage("Done."))
    await run(saver, after, proposal)
    msgs = await messages(saver)
    assert f'"status": "{status}"' in tool_results(msgs, "p1")[0]
    assert after.calls == 1
    assert isinstance(msgs[-1], AIMessage) and msgs[-1].content == "Done."


@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-043")
async def test_req042_req043_two_proposals_in_one_message_pause_once_and_resume_once(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("pa", "pb")), "Add two")
    (first,) = await pending_proposals(saver)
    assert first["changes"]["steps"][0]["spec"]["title"] == "Hours pa"
    offline.row = decided(first, "rejected")
    after = model(AIMessage("Done."))
    await run(saver, after, first)
    msgs = await messages(saver)
    assert await pending_proposals(saver) == []
    assert '"rejected"' in tool_results(msgs, "pa")[0]
    assert ONE_PER_TURN in tool_results(msgs, "pb")[0]
    assert after.calls == 1


@pytest.mark.req("REQ-042")
@pytest.mark.req("REQ-043")
async def test_req042_req043_a_resumed_model_that_proposes_again_is_refused(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    await run(saver, model(propose("p2"), AIMessage("Done.")), proposal)
    msgs = await messages(saver)
    assert ONE_PER_TURN in tool_results(msgs, "p2")[0]
    assert await pending_proposals(saver) == []


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize("how", ["reply", "human", "guard"])
async def test_req043_a_stale_proposal_calls_no_model(offline: SimpleNamespace, how: str) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    if how == "guard":
        # The guard node of turn 2 removes the dangling call of turn 1.
        await run_turn(saver, model(AIMessage("Hello.")), "Another question")
    else:
        graph = build_graph(model(AIMessage("x")), [lookup], saver)
        await graph.aupdate_state(
            {"configurable": {"thread_id": THREAD}},
            {"messages": [AIMessage("Reply.") if how == "reply" else HumanMessage("Next")]},
            as_node="agent",
        )
    offline.row = decided(proposal)
    after = model(AIMessage("never"))
    with structlog.testing.capture_logs() as logs:
        await run(saver, after, proposal)
    assert after.calls == 0
    assert [e["reason"] for e in logs if e["event"] == "agent_resume_skipped"] == [
        "nothing_to_resume"
    ]


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize("then", ["ai_message", "human_message"])
async def test_req043_a_thread_that_went_on_after_the_result_is_not_resumed(
    offline: SimpleNamespace, then: str
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    call = AIMessage(
        "", tool_calls=[{"name": JIRA_TOOL, "args": {"issue_key": "SYN-1"}, "id": "l1"}]
    )
    # The result of p1 is in the thread, then an AI message and its result; the model then fails.
    with pytest.raises(ModelDownError):
        await run(saver, model(call, fail_from=1), proposal)
    if then == "human_message":
        graph = build_graph(model(AIMessage("x")), [lookup], saver)
        await graph.aupdate_state(
            {"configurable": {"thread_id": THREAD}}, {"messages": [HumanMessage("Next")]}, "tools"
        )
    after = model(AIMessage("never"))
    with structlog.testing.capture_logs() as logs:
        await run(saver, after, proposal)
    assert after.calls == 0
    assert [e["reason"] for e in logs if e["event"] == "agent_resume_skipped"] == [
        "nothing_to_resume"
    ]


@pytest.mark.req("REQ-043")
async def test_req043_a_retry_after_a_model_error_continues_from_the_checkpoint(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    after = model(AIMessage("Done."), failures=1)
    with pytest.raises(ModelDownError):
        await run(saver, after, proposal)
    await run(saver, after, proposal)
    msgs = await messages(saver)
    assert len(tool_results(msgs, "p1")) == 1
    assert len(after.seen) == 1 and msgs[-1].content == "Done."


@pytest.mark.req("REQ-043")
async def test_req043_a_second_run_after_the_reply_is_a_no_op(offline: SimpleNamespace) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    after = model(AIMessage("Done."))
    await run(saver, after, proposal)
    await run(saver, after, proposal)
    assert after.calls == 1


@pytest.mark.req("REQ-043")
async def test_req043_the_handler_waits_for_the_lock_up_to_the_answer_timeout_plus_margin(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    await run(saver, model(AIMessage("Done.")), proposal)
    assert offline.waits == [1 + 15]


@pytest.mark.req("REQ-060")
async def test_req060_a_tenant_at_its_cap_gets_no_model_call_and_the_job_ends(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)

    async def over_cap() -> None:
        raise CapReachedError

    after = model(AIMessage("never"))
    with structlog.testing.capture_logs() as logs:
        await run(saver, after, proposal, cap=over_cap)
    assert after.calls == 0
    assert "agent_resume_capped" in [e["event"] for e in logs]


@pytest.mark.req("REQ-072")
async def test_req072_a_slow_model_raises_the_resume_timeout(offline: SimpleNamespace) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)
    with structlog.testing.capture_logs() as logs, pytest.raises(resume.ResumeTimeoutError):
        await run(saver, model(AIMessage("late"), slow=1), proposal)
    assert [e["log_level"] for e in logs if e["event"] == "agent_resume_timeout"] == ["error"]


@pytest.mark.req("REQ-072")
async def test_req072_a_timeout_error_from_the_set_up_is_not_a_resume_timeout(
    offline: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal)

    @asynccontextmanager
    async def broken(*_: Any) -> AsyncIterator[Any]:
        raise TimeoutError
        yield

    monkeypatch.setattr(resume, "turn_config", broken)
    with pytest.raises(TimeoutError) as caught:
        await run(saver, model(AIMessage("x")), proposal)
    assert not isinstance(caught.value, resume.ResumeTimeoutError)


@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("bad_payload", "bad_payload"),
        ("no_role", "not_management"),
        ("no_user", "not_management"),
        ("no_row", "no_proposal"),
        ("other_user", "user_mismatch"),
        ("undecided", "undecided"),
    ],
)
async def test_req066_req067_a_job_that_fails_a_check_calls_no_model(
    offline: SimpleNamespace, case: str, reason: str
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    offline.row = decided(proposal, "pending" if case == "undecided" else "approved")
    body = job(proposal["id"], **({"role": "management"} if case == "bad_payload" else {}))
    if case == "no_role":
        offline.roles = ("admin",)
    if case == "no_user":
        offline.roles = None
    if case == "no_row":
        offline.row = None
    if case == "other_user":
        offline.row = decided(proposal, user_id=uuid.UUID(STRANGER))
    after = model(AIMessage("never"))
    handler = resume.make_resume_handler(None, settings(), turn_factory=turns(saver, after))  # type: ignore[arg-type]
    with structlog.testing.capture_logs() as logs:
        await handler(None, body)  # type: ignore[arg-type]
    assert after.calls == 0
    (event,) = [e for e in logs if e["event"] == "agent_resume_skipped"]
    assert event["reason"] == reason
    assert await pending_proposals(saver) == [proposal]


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-077")
async def test_req039_req077_a_resumed_model_sees_the_removed_placeholder_for_a_lookup(
    offline: SimpleNamespace,
) -> None:
    saver = InMemorySaver()
    call = AIMessage(
        "", tool_calls=[{"name": JIRA_TOOL, "args": {"issue_key": "SYN-1"}, "id": "l1"}]
    )
    await run_turn(saver, model(call, propose("p1")), "Check SYN-1 and add it")
    (proposal,) = await pending_proposals(saver)
    assert all("synthetic text" not in str(m.content) for m in await messages(saver))
    offline.row = decided(proposal)
    after = model(AIMessage("Done."))
    await run(saver, after, proposal)
    seen = " ".join(str(m.content) for m in after.seen[0])
    assert REMOVED in seen and "synthetic text" not in seen


@pytest.mark.req("REQ-067")
def test_req067_without_an_ai_provider_the_factory_fails_fast() -> None:
    with pytest.raises(ValueError, match="AI_PROVIDER"):
        resume.make_resume_handler(None, settings())  # type: ignore[arg-type]


@pytest.mark.req("REQ-043")
def test_req043_the_job_contract_is_stable() -> None:
    proposal = uuid.UUID(int=9)
    assert resume.dedupe_key(proposal) == f"agent.resume:{proposal}"
    assert resume.resume_payload(proposal, USER) == {"proposal_id": str(proposal), "user_id": USER}
    assert (resume.KIND, resume.LANE) == ("agent.resume", "low")


# Postgres: role aiad_app, RLS, the real lock, the queue and the audit rows.


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    """Synthetic tenant, users, dashboard and chat session; wiped after the test."""
    engine = create_engine(migrated_url)

    def wipe(conn: Any) -> None:
        for table in ("job", "audit_event", "widget_proposal", "chat_session", "dashboard"):
            conn.execute(text(f"DELETE FROM app.{table} WHERE tenant_id LIKE 'resume-%'"))  # noqa: S608
        conn.execute(text("DELETE FROM app.user_account WHERE tenant_id LIKE 'resume-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'resume-%'"))
        # test_live_lookup scans every checkpoint row for data blocks, so leave none behind.
        for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
            conn.execute(text(f"DELETE FROM agent.{table} WHERE thread_id = :t"), {"t": THREAD})  # noqa: S608

    with engine.begin() as conn:
        wipe(conn)
        for tenant in (TENANT, OTHER_TENANT):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', false)"
                ),
                {"t": tenant},
            )
        accounts = (
            (TENANT, USER, "management"),
            (TENANT, STRANGER, "admin"),
            (OTHER_TENANT, FOREIGN, "management"),
        )
        for tenant, user, role in accounts:
            conn.execute(
                text(
                    "INSERT INTO app.user_account (user_id, tenant_id, entra_object_id,"
                    " display_name, email, roles)"
                    " VALUES (CAST(:u AS uuid), :t, CAST(:u AS text), 'Synthetic',"
                    " 's@example.test', ARRAY[:r])"
                ),
                {"u": user, "t": tenant, "r": role},
            )
        conn.execute(
            text(
                "INSERT INTO app.dashboard (id, tenant_id, owner_id, title)"
                " VALUES (:b, :t, :u, 'Synthetic board')"
            ),
            {"b": BOARD, "t": TENANT, "u": USER},
        )
        conn.execute(
            text("INSERT INTO app.chat_session (id, tenant_id, owner_id) VALUES (:s, :t, :u)"),
            {"s": SESSION, "t": TENANT, "u": USER},
        )
    yield engine
    with engine.begin() as conn:
        wipe(conn)
    engine.dispose()


def store(owner: Engine, proposal: dict[str, Any], status: str = "approved") -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.widget_proposal (id, tenant_id, user_id, session_id,"
                " dashboard_id, changes, base_hash, spec_hash) VALUES (:i, :t, :u, :s, :b,"
                " CAST(:changes AS jsonb), :base, :h)"
            ),
            {
                "i": proposal["id"],
                "t": TENANT,
                "u": USER,
                "s": SESSION,
                "b": BOARD,
                "changes": json.dumps(proposal["changes"]),
                "base": proposal["base"],
                "h": proposal["hash"],
            },
        )
        if status != "pending":
            conn.execute(
                text(
                    "UPDATE app.widget_proposal SET status = :st, approver_id = :u,"
                    " decided_at = now() WHERE id = :i"
                ),
                {"st": status, "u": USER, "i": proposal["id"]},
            )


def counts(owner: Engine) -> tuple[int, int, int]:
    with owner.connect() as conn:
        return tuple(
            conn.execute(text(sql)).scalar_one()
            for sql in (
                "SELECT count(*) FROM app.widget",
                "SELECT count(*) FROM app.widget_proposal",
                "SELECT count(*) FROM app.audit_event WHERE step_type = 'approval'",
            )
        )


@pytest.fixture
async def app_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def worker_engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(role_url(migrated_url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD"))
    yield engine
    await engine.dispose()


@pytest.mark.integration
@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
async def test_req066_req067_postgres_resume_as_aiad_app_changes_no_widget_or_decision(
    owner: Engine,
    app_engine: AsyncEngine,
    migrated_url: str,  # noqa: F811
) -> None:
    conninfo = role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD").replace("+psycopg", "")

    @asynccontextmanager
    async def saver_of(context: TenantContext) -> AsyncIterator[Any]:
        async with open_checkpointer(conninfo, context.tenant_id, context.user_id) as saver:
            yield saver

    async with open_checkpointer(conninfo, TENANT, USER) as saver:
        await run_turn(saver, model(propose("p1")), "Add it")
        (proposal,) = await pending_proposals(saver)
    store(owner, proposal)
    before = counts(owner)

    after = model(AIMessage("Done."))

    @asynccontextmanager
    async def open_turn(context: TenantContext, **kw: Any) -> AsyncIterator[Turn]:
        async with saver_of(context) as saver, turns(saver, after)(context, **kw) as turn:
            yield turn

    handler = resume.make_resume_handler(app_engine, settings(), turn_factory=open_turn)
    await handler(None, job(proposal["id"]))  # type: ignore[arg-type]

    async with open_checkpointer(conninfo, TENANT, USER) as saver:
        msgs = await messages(saver)
    assert '"approved"' in tool_results(msgs, "p1")[0] and msgs[-1].content == "Done."
    assert counts(owner) == before


@pytest.mark.integration
@pytest.mark.req("REQ-066")
@pytest.mark.req("REQ-067")
@pytest.mark.parametrize(
    ("who", "tenant", "reason"),
    [
        (STRANGER, TENANT, "not_management"),
        (FOREIGN, OTHER_TENANT, "no_proposal"),  # a Management user of another tenant
    ],
)
async def test_req066_req067_rls_hides_what_the_user_may_not_resume(
    owner: Engine, app_engine: AsyncEngine, who: str, tenant: str, reason: str
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    store(owner, proposal)
    after = model(AIMessage("never"))
    handler = resume.make_resume_handler(app_engine, settings(), turn_factory=turns(saver, after))
    body = Job(
        uuid.uuid4(), tenant, "low", resume.KIND, job(proposal["id"], who).payload, 1, 5, "w"
    )
    before = counts(owner)
    with structlog.testing.capture_logs() as logs:
        await handler(None, body)  # type: ignore[arg-type]
    assert after.calls == 0 and counts(owner) == before
    assert [(e["event"], e["reason"]) for e in logs] == [("agent_resume_skipped", reason)]


@pytest.mark.integration
@pytest.mark.req("REQ-043")
async def test_req043_the_handler_waits_for_a_busy_thread_and_then_gives_up(
    owner: Engine, app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    store(owner, proposal)
    monkeypatch.setattr(resume, "LOCK_MARGIN_SECONDS", -0.2)  # bound: 0.8 s

    async def hold(seconds: float) -> None:
        async with thread_lock(app_engine, THREAD, wait_seconds=0):
            await asyncio.sleep(seconds)

    after = model(AIMessage("Done."))
    handler = resume.make_resume_handler(app_engine, settings(), turn_factory=turns(saver, after))
    holder = asyncio.create_task(hold(0.3))
    await asyncio.sleep(0.1)
    await handler(None, job(proposal["id"]))  # type: ignore[arg-type]
    await holder
    assert after.calls == 1

    holder = asyncio.create_task(hold(3))
    await asyncio.sleep(0.1)
    with pytest.raises(ThreadBusyError):
        await handler(None, job(proposal["id"]))  # type: ignore[arg-type]
    holder.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await holder


async def attempts(
    owner: Engine, app_engine: AsyncEngine, worker_engine: AsyncEngine, scripted: Scripted, n: int
) -> tuple[list[dict[str, Any]], str]:
    """Run the queued job n times through process(); return its rows and the proposal ID."""
    saver = InMemorySaver()
    await run_turn(saver, model(propose("p1")), "Add it")
    (proposal,) = await pending_proposals(saver)
    store(owner, proposal)
    audit = AuditCallback(AuditWriter(app_engine), lambda *_: Decimal(0), TENANT, USER)
    handler = resume.make_resume_handler(
        app_engine, settings(), turn_factory=turns(saver, scripted, callbacks=(audit,))
    )
    with owner.begin() as conn:
        # claim() takes any tenant's due job, so the queue holds only this one.
        conn.execute(text("DELETE FROM app.job"))
        job_id = conn.execute(
            text(
                "INSERT INTO app.job (tenant_id, lane, kind, payload, max_attempts)"
                " VALUES (:t, 'low', :k, CAST(:p AS jsonb), 2) RETURNING id"
            ),
            {
                "t": TENANT,
                "k": resume.KIND,
                "p": json.dumps(job(proposal["id"]).payload),
            },
        ).scalar_one()
    rows: list[dict[str, Any]] = []
    for _ in range(n):
        with owner.begin() as conn:
            conn.execute(text("UPDATE app.job SET run_after = now() WHERE id = :i"), {"i": job_id})
        claimed = await claim(worker_engine, "w1", ALL_LANES, timedelta(minutes=5))
        if claimed is None or claimed.id != job_id:
            raise RuntimeError(
                "the worker did not claim the test's job"
            )  # a queue fault, not an audit gap
        await process(worker_engine, {resume.KIND: handler}, claimed)
        with owner.connect() as conn:
            rows.append(
                dict(
                    conn.execute(text("SELECT * FROM app.job WHERE id = :i"), {"i": job_id})
                    .mappings()
                    .one()
                )
            )
    return rows, proposal["id"]


@pytest.mark.integration
@pytest.mark.req("REQ-072")
async def test_req072_timeouts_to_max_attempts_fail_the_job_and_keep_the_decision(
    owner: Engine, app_engine: AsyncEngine, worker_engine: AsyncEngine
) -> None:
    rows, proposal_id = await attempts(
        owner, app_engine, worker_engine, model(AIMessage("x"), slow=9), 2
    )
    assert [r["status"] for r in rows] == ["queued", "failed"]
    assert [r["attempts"] for r in rows] == [1, 2]
    assert [r["last_error"] for r in rows] == ["ResumeTimeoutError"] * 2
    with owner.connect() as conn:
        status = conn.execute(
            text("SELECT status FROM app.widget_proposal WHERE id = :i AND tenant_id = :t"),
            {"i": proposal_id, "t": TENANT},
        ).scalar_one()
    assert status == "approved"


def model_call_statuses(owner: Engine) -> list[str]:
    with owner.connect() as conn:
        return list(
            conn.execute(
                text(
                    "SELECT status FROM app.audit_event WHERE step_type = 'model_call'"
                    " AND tenant_id = :t AND user_id = :u ORDER BY occurred_at"
                ),
                {"t": TENANT, "u": USER},
            )
            .scalars()
            .all()
        )


@pytest.mark.integration
@pytest.mark.req("REQ-055")
async def test_req055_attempt_two_ends_done_and_writes_an_ok_model_call_row(
    owner: Engine, app_engine: AsyncEngine, worker_engine: AsyncEngine
) -> None:
    rows, _ = await attempts(owner, app_engine, worker_engine, model(AIMessage("Done."), slow=1), 2)
    assert [r["status"] for r in rows] == ["queued", "done"]
    assert rows[0]["last_error"] == "ResumeTimeoutError"
    statuses = model_call_statuses(owner)
    assert statuses[-1] == "ok" and statuses.count("ok") == 1


@pytest.mark.integration
@pytest.mark.req("REQ-055")
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="AIAD-354: a model call cancelled by the resume timeout writes no stopped "
    "model_call row",
)
async def test_req055_the_timed_out_attempt_writes_a_stopped_model_call_row(
    owner: Engine, app_engine: AsyncEngine, worker_engine: AsyncEngine
) -> None:
    await attempts(owner, app_engine, worker_engine, model(AIMessage("Done."), slow=1), 2)
    assert model_call_statuses(owner) == ["stopped", "ok"]
