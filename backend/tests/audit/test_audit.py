"""Audit log and agent callback (REQ-055), PostgreSQL 16 needed. Synthetic data only."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langchain_core.tools import tool
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.audit.callback import AuditCallback
from aiad.audit.writer import AuditEvent, AuditWriter
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_engine, role_url

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-055")]

TENANT, OTHER = "audit-one", "audit-two"
USER = "user-a"


class FakeModel(BaseChatModel):
    """Returns a fixed answer with token usage; no network."""

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kw: Any
    ) -> ChatResult:
        message = AIMessage(
            content="answer",
            usage_metadata={"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])


def cost(model: str, tokens_in: int, tokens_out: int) -> Decimal:
    return Decimal("0.000002") * tokens_in + Decimal("0.00001") * tokens_out


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        for tenant in (TENANT, OTHER):
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status, is_eval)"
                    " VALUES (:t, :t, 'live', false) ON CONFLICT DO NOTHING"
                ),
                {"t": tenant},
            )
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'audit-%'"))
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.audit_event WHERE tenant_id LIKE 'audit-%'"))
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id LIKE 'audit-%'"))
    engine.dispose()


@pytest_asyncio.fixture
async def writer(migrated_url: str, owner: Engine) -> AsyncIterator[AuditWriter]:  # noqa: F811
    engine: AsyncEngine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD")
    )
    yield AuditWriter(engine)
    await engine.dispose()


def _rows(owner: Engine, tenant: str = TENANT) -> list[Any]:
    with owner.connect() as conn:
        return list(
            conn.execute(
                text(
                    "SELECT step_type, tool_name, status, tokens_in, tokens_out, cost_usd,"
                    " duration_ms, request_id, user_id FROM app.audit_event"
                    " WHERE tenant_id = :t ORDER BY occurred_at, step_type"
                ),
                {"t": tenant},
            ).mappings()
        )


def _callback(writer: AuditWriter) -> AuditCallback:
    return AuditCallback(writer, cost, TENANT, USER, request_id="req-1")


@tool
async def lookup(topic: str) -> str:
    """Return a fixed fact."""
    return f"fact about {topic}"


@tool
async def run_curated_sql(query: str) -> str:
    """Pretend to run a query."""
    return "1 row"


async def _question(inputs: dict[str, Any], config: RunnableConfig) -> str:
    model = FakeModel()
    await model.ainvoke("hello", config)
    await lookup.ainvoke({"topic": "alpha"}, config)
    await lookup.ainvoke({"topic": "beta"}, config)
    await run_curated_sql.ainvoke({"query": "SELECT 1"}, config)
    return "done"


async def test_req055_answer_with_two_tools_and_one_sql_writes_every_step(
    writer: AuditWriter, owner: Engine
) -> None:
    await RunnableLambda(_question).ainvoke(
        {"question": "How many hours?"}, {"callbacks": [_callback(writer)]}
    )
    rows = _rows(owner)
    kinds = sorted(r["step_type"] for r in rows)
    assert kinds == ["model_call", "question", "sql", "tool_call", "tool_call"]
    assert {r["status"] for r in rows} == {"ok"}
    assert {r["request_id"] for r in rows} == {"req-1"}
    model = next(r for r in rows if r["step_type"] == "model_call")
    assert (model["tokens_in"], model["tokens_out"]) == (1000, 500)
    assert model["cost_usd"] == Decimal("0.007000")
    assert all(r["duration_ms"] >= 0 for r in rows)
    sql = next(r for r in rows if r["step_type"] == "sql")
    assert sql["tool_name"] == "run_curated_sql"


async def test_req055_tokens_are_counted_once_per_answer(
    writer: AuditWriter, owner: Engine
) -> None:
    await RunnableLambda(_question).ainvoke({"question": "q"}, {"callbacks": [_callback(writer)]})
    assert sum(r["tokens_in"] + r["tokens_out"] for r in _rows(owner)) == 1500


async def test_req055_failed_tool_records_failed_steps(writer: AuditWriter, owner: Engine) -> None:
    async def failing(inputs: dict[str, Any], config: RunnableConfig) -> str:
        await lookup.ainvoke({"topic": "x"}, config)
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        await RunnableLambda(failing).ainvoke({"question": "q"}, {"callbacks": [_callback(writer)]})
    by_type = {r["step_type"]: r["status"] for r in _rows(owner)}
    assert by_type == {"tool_call": "ok", "question": "failed"}


async def test_req055_stopped_answer_writes_a_stopped_row(
    writer: AuditWriter, owner: Engine
) -> None:
    started = asyncio.Event()

    async def slow(inputs: dict[str, Any], config: RunnableConfig) -> str:
        started.set()
        await asyncio.sleep(30)
        return "never"

    task = asyncio.create_task(
        RunnableLambda(slow).ainvoke({"question": "q"}, {"callbacks": [_callback(writer)]})
    )
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [(r["step_type"], r["status"]) for r in _rows(owner)] == [("question", "stopped")]


async def test_req055_failed_tool_step_itself_is_recorded(
    writer: AuditWriter, owner: Engine
) -> None:
    @tool
    async def broken(topic: str) -> str:
        """Always fails."""
        raise RuntimeError("tool down")

    async def run(inputs: dict[str, Any], config: RunnableConfig) -> None:
        await broken.ainvoke({"topic": "x"}, config)

    with pytest.raises(RuntimeError):
        await RunnableLambda(run).ainvoke({"question": "q"}, {"callbacks": [_callback(writer)]})
    assert {(r["step_type"], r["status"]) for r in _rows(owner)} == {
        ("tool_call", "failed"),
        ("question", "failed"),
    }


async def test_req055_row_for_another_tenant_or_user_is_rejected(writer: AuditWriter) -> None:
    class Wrong(AuditWriter):
        async def write(self, event: AuditEvent) -> None:
            # Context says one tenant, the row names another.
            async with self._engine.begin() as conn:
                await conn.execute(
                    text(
                        "SELECT set_config('app.tenant_id', :t, true),"
                        " set_config('app.user_id', :u, true)"
                    ),
                    {"t": OTHER, "u": USER},
                )
                await conn.execute(
                    text(
                        "INSERT INTO app.audit_event (tenant_id, user_id, step_type, status)"
                        " VALUES (:t, :u, 'question', 'ok')"
                    ),
                    {"t": TENANT, "u": USER},
                )

    wrong = Wrong(writer._engine)  # noqa: SLF001
    with pytest.raises(DBAPIError, match="row-level security"):
        await wrong.write(AuditEvent(TENANT, USER, "question", "ok"))


def test_req055_aiad_app_reads_only_its_tenant(migrated_url: str, owner: Engine) -> None:  # noqa: F811
    with owner.begin() as conn:
        for tenant in (TENANT, OTHER):
            conn.execute(
                text(
                    "INSERT INTO app.audit_event (tenant_id, user_id, step_type, status)"
                    " VALUES (:t, 'u', 'question', 'ok')"
                ),
                {"t": tenant},
            )
    app = role_engine(migrated_url, "aiad_app")
    with app.begin() as conn:
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": TENANT})
        seen = conn.execute(text("SELECT DISTINCT tenant_id FROM app.audit_event")).scalars().all()
    app.dispose()
    assert seen == [TENANT]


@pytest.mark.parametrize("role", ["aiad_app", "aiad_ai"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE app.audit_event SET status = 'ok'",
        "DELETE FROM app.audit_event",
        "TRUNCATE app.audit_event",
    ],
)
def test_req055_roles_cannot_change_or_delete_audit_rows(
    migrated_url: str,  # noqa: F811
    owner: Engine,
    role: str,
    statement: str,
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.audit_event (tenant_id, user_id, step_type, status)"
                " VALUES (:t, 'u', 'question', 'ok')"
            ),
            {"t": TENANT},
        )
    engine = create_engine(migrated_url)
    with engine.connect() as conn:
        # The superuser steps down to the role, so its grants decide.
        conn.execute(text(f"SET ROLE {role}"))
        with pytest.raises(DBAPIError, match="permission denied"):
            conn.execute(text(statement))
    engine.dispose()
    assert len(_rows(owner)) == 1
