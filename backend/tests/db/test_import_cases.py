"""Import and Staging eval step for two synthetic tenants, on a real database (AIAD-213)."""

import asyncio
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, text

from aiad import cli
from aiad.eval.runner import Answer
from isolation.support import role_url

pytestmark = pytest.mark.integration

TENANTS = ("syn-eval-a", "syn-eval-b")
FILE = "\n".join(
    f"- {{id: q{i}, question: 'Synthetic question {i}?', kind: number, expected_number: {i}}}"
    for i in range(1, 11)
)


class _Prices:
    @staticmethod
    def parse(_raw: str) -> "_Prices":
        return _Prices()

    def cost_usd(self, _model: str, _i: int, _o: int) -> Decimal:
        return Decimal(0)


@pytest.fixture(autouse=True)
def _loop_policy(event_loop_policy: asyncio.AbstractEventLoopPolicy) -> Iterator[None]:
    """The CLI calls asyncio.run itself; psycopg async needs the selector loop on Windows."""
    previous = asyncio.get_event_loop_policy()
    asyncio.set_event_loop_policy(event_loop_policy)
    yield
    asyncio.set_event_loop_policy(previous)


@pytest.fixture
def tenants(migrated_url: str) -> Iterator[str]:
    engine = create_engine(migrated_url)

    def clean(conn: Any) -> None:
        for sql in (
            "DELETE FROM app.eval_run WHERE tenant_id = ANY(:t)",
            "DELETE FROM app.eval_case WHERE tenant_id = ANY(:t)",
        ):
            conn.execute(text(sql), {"t": list(TENANTS)})
        conn.execute(text("DELETE FROM app.tenant WHERE tenant_id = ANY(:t)"), {"t": list(TENANTS)})

    with engine.begin() as conn:
        clean(conn)
        for tenant in TENANTS:
            conn.execute(
                text(
                    "INSERT INTO app.tenant (tenant_id, display_name, status)"
                    " VALUES (:t, :t, 'live')"
                ),
                {"t": tenant},
            )
    yield migrated_url
    with engine.begin() as conn:
        clean(conn)
    engine.dispose()


def _settings(url: str, env: str) -> Any:
    class Settings:
        aiad_env = env
        ai_provider = "fake"
        ai_chat_model = "chat"
        ai_small_model = "small"
        ai_price_table = "{}"
        database_pool_size = 1

        def owner_database_url(self) -> str:
            return role_url(url, "aiad_owner", "AIAD_OWNER_DB_PASSWORD")

        def worker_database_url(self) -> str:
            return role_url(url, "aiad_worker", "AIAD_WORKER_DB_PASSWORD")

        def database_url(self) -> str:
            return role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD")

        def model_copy(self, update: dict[str, str]) -> "Settings":
            return self

    return Settings()


def _agent_for(wrong: int) -> Any:
    """A fake agent that answers the first `wrong` questions with a wrong number."""

    def turn_agent(_turns: object, _tenant: str, _cost: object) -> Any:
        async def answer(question: str) -> Answer:
            n = int(question.split()[2].rstrip("?"))
            return Answer(str(n + 100 if n <= wrong else n), 5, 5, Decimal(0))

        return answer

    return turn_agent


def _run(
    args: list[str], url: str, env: str, monkeypatch: pytest.MonkeyPatch, wrong: int = 0
) -> int:
    monkeypatch.setattr(cli, "get_settings", lambda: _settings(url, env))
    monkeypatch.setattr(cli, "build_provider", lambda _s: object())
    monkeypatch.setattr(cli, "PriceTable", _Prices)
    monkeypatch.setattr(cli, "_turn_factory", lambda *_a: object())
    monkeypatch.setattr(cli, "turn_agent", _agent_for(wrong))
    return cli.main(args)


def _scalar(url: str, sql: str, **params: Any) -> Any:
    engine = create_engine(url)
    with engine.connect() as conn:
        value = conn.execute(text(sql), params).scalar()
    engine.dispose()
    return value


@pytest.mark.req("REQ-080")
def test_req080_import_then_the_staging_eval_scores_each_tenant(
    tenants: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "cases.yaml"
    file.write_text(FILE, encoding="utf-8")
    for tenant in TENANTS:
        assert (
            _run(
                ["eval-cases", "import", "--tenant", tenant, str(file)],
                tenants,
                "staging",
                monkeypatch,
            )
            == 0
        )
    # 10 of 10 pass for tenant a; 9 of 10 (90%) pass the threshold; 8 of 10 fail it.
    assert (
        _run(
            ["eval", "--set", "management", "--tenant", TENANTS[0]], tenants, "staging", monkeypatch
        )
        == 0
    )
    assert (
        _run(
            ["eval", "--set", "management", "--tenant", TENANTS[1]],
            tenants,
            "staging",
            monkeypatch,
            wrong=1,
        )
        == 0
    )
    assert (
        _run(
            ["eval", "--set", "management", "--tenant", TENANTS[1]],
            tenants,
            "staging",
            monkeypatch,
            wrong=2,
        )
        == 1
    )
    sql = "SELECT count(*) FROM app.eval_run WHERE tenant_id = :t AND set_name = 'management'"
    assert _scalar(tenants, sql, t=TENANTS[0]) == 10
    assert _scalar(tenants, sql, t=TENANTS[1]) == 20
    # REQ-078: no result row keeps answer text.
    both = (
        "SELECT count(*) FROM app.eval_run WHERE tenant_id = ANY(:ts) AND answer_text IS NOT NULL"
    )
    assert _scalar(tenants, both, ts=list(TENANTS)) == 0


@pytest.mark.req("REQ-080")
def test_req080_a_second_import_replaces_the_earlier_cases_of_that_tenant_only(
    tenants: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "cases.yaml"
    file.write_text(FILE, encoding="utf-8")
    for tenant in TENANTS:
        _run(
            ["eval-cases", "import", "--tenant", tenant, str(file)], tenants, "staging", monkeypatch
        )
    file.write_text(FILE.splitlines()[0], encoding="utf-8")
    assert (
        _run(
            ["eval-cases", "import", "--tenant", TENANTS[0], str(file)],
            tenants,
            "staging",
            monkeypatch,
        )
        == 0
    )
    count = "SELECT count(*) FROM app.eval_case WHERE tenant_id = :t"
    assert (_scalar(tenants, count, t=TENANTS[0]), _scalar(tenants, count, t=TENANTS[1])) == (1, 10)


@pytest.mark.req("REQ-078")
def test_req078_dev_imports_nothing_and_an_unknown_tenant_exits_1(
    tenants: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    file = tmp_path / "cases.yaml"
    file.write_text(FILE, encoding="utf-8")
    assert (
        _run(
            ["eval-cases", "import", "--tenant", TENANTS[0], str(file)], tenants, "dev", monkeypatch
        )
        == 1
    )
    assert (
        _scalar(tenants, "SELECT count(*) FROM app.eval_case WHERE tenant_id = :t", t=TENANTS[0])
        == 0
    )
    assert (
        _run(
            ["eval-cases", "import", "--tenant", "syn-none", str(file)],
            tenants,
            "staging",
            monkeypatch,
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "unknown tenant: syn-none" in err and "Synthetic question" not in err
