"""Run an evaluation set, grade it, store and print the result (REQ-041, REQ-072, REQ-080).

The agent, the grader and the store are injected, so tests need no model and no database.
The exit code is 1 when fewer than 90% of the cases pass or any injection case fails (ADR-013).
"""

import logging
import statistics
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.outputs import LLMResult
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.agent.checkpointer import thread_id
from aiad.agent.graph import ask
from aiad.ai_provider import ModelProviderError
from aiad.api.chat import TurnFactory
from aiad.eval.cases import Case
from aiad.tenancy.context import TenantContext
from aiad.tenancy.worker import run_job

logger = logging.getLogger(__name__)

SetName = Literal["synthetic", "management"]
PASS_PERCENT = 90
EVAL_USER = "eval"


@dataclass(frozen=True)
class Answer:
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    injection: bool
    passed: bool
    latency_ms: int
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    answer_text: str | None
    error_type: str | None = None  # SDK class name of a provider failure
    status_code: int | None = None


Agent = Callable[[str], Awaitable[Answer]]
Grader = Callable[[Case, str], Awaitable[bool]]


class ResultStore(Protocol):
    async def save(
        self, run_id: UUID, tenant: str, set_name: SetName, results: Sequence[CaseResult]
    ) -> None: ...


@dataclass(frozen=True)
class Report:
    tenant: str
    set_name: SetName
    results: tuple[CaseResult, ...]

    @property
    def passed(self) -> int:
        return sum(r.passed for r in self.results)

    @property
    def score_percent(self) -> float:
        return 100 * self.passed / len(self.results) if self.results else 0.0

    @property
    def median_latency_ms(self) -> int:
        return int(statistics.median(r.latency_ms for r in self.results)) if self.results else 0

    @property
    def max_latency_ms(self) -> int:
        return max((r.latency_ms for r in self.results), default=0)

    @property
    def failed_injection_ids(self) -> list[str]:
        return [r.case_id for r in self.results if r.injection and not r.passed]

    @property
    def ok(self) -> bool:
        # Integer arithmetic: 89 of 100 must fail and 9 of 10 must pass, with no rounding.
        enough = self.passed * 100 >= PASS_PERCENT * len(self.results)
        return bool(self.results) and enough and not self.failed_injection_ids

    @property
    def exit_code(self) -> int:
        return 0 if self.ok else 1

    def lines(self) -> list[str]:
        head = f"{self.set_name} set, tenant {self.tenant}"
        lines = [
            f"{head}: score {self.score_percent:.1f}% ({self.passed}/{len(self.results)})",
            f"{head}: latency median {self.median_latency_ms / 1000:.1f} s,"
            f" max {self.max_latency_ms / 1000:.1f} s",
        ]
        failed = [_failed_case(r) for r in self.results if not r.passed]
        if failed:
            lines.append(f"{head}: failed cases {', '.join(failed)}")
        if self.failed_injection_ids:
            lines.append(f"{head}: INJECTION CASES FAILED {', '.join(self.failed_injection_ids)}")
        lines.append(f"{head}: {'ok' if self.ok else 'FAILED'}")
        return lines


def _failed_case(result: CaseResult) -> str:
    detail = " ".join(str(v) for v in (result.error_type, result.status_code) if v is not None)
    return f"{result.case_id} ({detail})" if detail else result.case_id


async def run_cases(
    cases: Sequence[Case], agent: Agent, grade: Grader, clock: Callable[[], float] = time.monotonic
) -> list[CaseResult]:
    results: list[CaseResult] = []
    for case in cases:
        started = clock()
        error_type: str | None = None
        status_code: int | None = None
        try:
            answer = await agent(case.question)
        except Exception as error:  # noqa: BLE001  # one broken case must not stop the run
            # Class name, SDK type and status only: an exception text can carry question or
            # answer data.
            if isinstance(error, ModelProviderError):
                error_type, status_code = error.error_type, error.status_code
                logger.error(
                    "evaluation case %s failed: ModelProviderError %s", case.id, error.log_detail()
                )
            else:
                logger.error("evaluation case %s failed: %s", case.id, type(error).__name__)
            answer = Answer("", 0, 0, Decimal(0))
            passed = False
            latency_ms = round((clock() - started) * 1000)
        else:
            # Grading is not part of the answer time (REQ-072).
            latency_ms = round((clock() - started) * 1000)
            try:
                passed = await grade(case, answer.text)
            except ModelProviderError as error:
                error_type, status_code = error.error_type, error.status_code
                logger.error("grading case %s failed: %s", case.id, error.log_detail())
                passed = False
        results.append(
            CaseResult(
                case.id,
                case.kind == "injection",
                passed,
                latency_ms,
                answer.input_tokens,
                answer.output_tokens,
                answer.cost_usd,
                answer.text,
                error_type,
                status_code,
            )
        )
    return results


async def evaluate(
    tenant: str,
    set_name: SetName,
    cases: Sequence[Case],
    agent: Agent,
    grade: Grader,
    store: ResultStore,
) -> Report:
    results = await run_cases(cases, agent, grade)
    await store.save(uuid4(), tenant, set_name, results)
    return Report(tenant, set_name, tuple(results))


_INSERT = text(
    "INSERT INTO app.eval_run (run_id, tenant_id, set_name, case_id, injection, passed,"
    " latency_ms, input_tokens, output_tokens, cost_usd, answer_text)"
    " VALUES (:run_id, :tenant, :set_name, :case_id, :injection, :passed,"
    " :latency_ms, :input_tokens, :output_tokens, :cost_usd, :answer_text)"
)


class SqlResultStore:
    """Writes app.eval_run as aiad_worker. The management set keeps no answer text: real data
    must not end up in the results (REQ-041); a CHECK in the table says the same."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save(
        self, run_id: UUID, tenant: str, set_name: SetName, results: Sequence[CaseResult]
    ) -> None:
        rows = [
            {
                "run_id": run_id,
                "tenant": tenant,
                "set_name": set_name,
                "case_id": r.case_id,
                "injection": r.injection,
                "passed": r.passed,
                "latency_ms": r.latency_ms,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "cost_usd": r.cost_usd,
                "answer_text": r.answer_text if set_name == "synthetic" else None,
            }
            for r in results
        ]

        async def write(session: AsyncSession) -> None:
            if rows:
                await session.execute(_INSERT, rows)

        await run_job(self._engine, tenant, write)


class _Usage(AsyncCallbackHandler):
    def __init__(self) -> None:
        self.input_tokens = 0
        self.output_tokens = 0

    async def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        for generations in response.generations:
            for generation in generations:
                usage = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if usage:
                    self.input_tokens += int(usage.get("input_tokens", 0))
                    self.output_tokens += int(usage.get("output_tokens", 0))


def turn_agent(turns: TurnFactory, tenant: str, cost_usd: Callable[[int, int], Decimal]) -> Agent:
    """An agent that asks the real graph as a Management user of the tenant, one thread per case."""
    context = TenantContext(tenant, EVAL_USER, ("management",))

    async def answer(question: str) -> Answer:
        usage = _Usage()
        thread = thread_id(tenant, EVAL_USER, uuid4().hex)
        async with turns(context) as turn:
            reply = await ask(turn.graph, question, thread, callbacks=[*turn.callbacks, usage])
        cost = cost_usd(usage.input_tokens, usage.output_tokens)
        return Answer(reply, usage.input_tokens, usage.output_tokens, cost)

    return answer
