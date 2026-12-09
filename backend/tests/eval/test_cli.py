from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr

from aiad import cli
from aiad.eval.cases import Case
from aiad.eval.runner import CaseResult, Report
from aiad.tenancy.context import TenantContext


class FakeConn:
    def __init__(self, tenants: Sequence[str]) -> None:
        self._tenants = tenants

    async def __aenter__(self) -> "FakeConn":
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    async def execute(self, _statement: object) -> list[tuple[str]]:
        return [(t,) for t in self._tenants]


class FakeEngine:
    def __init__(self, tenants: Sequence[str] = ()) -> None:
        self._tenants = tenants
        self.disposed = False

    def connect(self) -> FakeConn:
        return FakeConn(self._tenants)

    async def dispose(self) -> None:
        self.disposed = True


class Settings:
    ai_provider: str | None = "openai"
    ai_chat_model = "chat"
    ai_small_model = "small"
    ai_price_table = "{}"

    def database_url(self) -> str:
        return "postgresql+psycopg://app"

    def owner_database_url(self) -> str:
        return "postgresql+psycopg://owner"

    def model_copy(self, update: dict[str, str]) -> "Settings":
        return self


class Prices:
    @staticmethod
    def parse(_raw: str) -> "Prices":
        return Prices()

    def cost_usd(self, _model: str, i: int, o: int) -> Decimal:
        return Decimal(i + o)


class Harness:
    """Patches the outside of `_eval` and records what it was called with."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tenants: Sequence[str],
        failing: Sequence[str] = (),
        without_cases: Sequence[str] = (),
    ) -> None:
        self.owner = FakeEngine(tenants)
        self.worker = FakeEngine()
        self.evaluated: list[tuple[str, str]] = []
        self.loaded: list[tuple[str, str, int | None]] = []
        failing_set = set(failing)
        one = [Case("c1", "Q?", "number", Decimal(1))]

        def make_report(tenant: str, set_name: str, passed: bool) -> Report:
            row = CaseResult("c1", False, passed, 10, 1, 1, Decimal(0), "a")
            return Report(tenant, set_name, (row,))  # type: ignore[arg-type]

        async def evaluate(tenant: str, set_name: str, *_rest: Any) -> Report:
            self.evaluated.append((tenant, set_name))
            return make_report(tenant, set_name, tenant not in failing_set)

        def load_synthetic(_dir: object, limit: int | None) -> list[Case]:
            self.loaded.append(("eval", "synthetic", limit))
            return [] if "eval" in without_cases else one

        async def load_management(_engine: object, tenant: str, limit: int | None) -> list[Case]:
            self.loaded.append((tenant, "management", limit))
            return [] if tenant in without_cases else one

        monkeypatch.setattr(cli, "get_settings", lambda: Settings())
        monkeypatch.setattr(cli, "create_async_engine", lambda _url: self.owner)
        monkeypatch.setattr(cli, "create_worker_engine", lambda _settings: self.worker)
        monkeypatch.setattr(cli, "build_provider", lambda _settings: object())
        monkeypatch.setattr(cli, "PriceTable", Prices)
        monkeypatch.setattr(cli, "_turn_factory", lambda *_a: object())
        monkeypatch.setattr(cli, "turn_agent", lambda *_a: object())
        monkeypatch.setattr(cli, "evaluate", evaluate)
        monkeypatch.setattr(cli, "load_synthetic", load_synthetic)
        monkeypatch.setattr(cli, "load_management", load_management)


@pytest.mark.req("REQ-041")
def test_req041_the_synthetic_set_runs_on_the_eval_tenant(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention"])
    assert cli.main(["eval", "--cases", "10"]) == 0
    assert harness.evaluated == [("eval", "synthetic")]
    assert harness.loaded == [("eval", "synthetic", 10)]
    assert "score 100.0%" in capsys.readouterr().out
    assert harness.owner.disposed and harness.worker.disposed


def _unwired(*_args: object) -> object:
    raise NotImplementedError


@pytest.mark.req("REQ-041")
def test_req041_a_tenant_without_management_cases_is_skipped_with_a_warning(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention", "ew-tec"], without_cases=["ew-tec"])
    assert cli.main(["eval", "--set", "management"]) == 0
    assert harness.evaluated == [("code-invention", "management")]
    out = capsys.readouterr().out
    assert "eval skipped (tenant ew-tec)" in out
    assert "code-invention" not in out.split("eval skipped")[1]


@pytest.mark.req("REQ-041")
def test_req041_every_tenant_without_cases_exits_0_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = Harness(monkeypatch, tenants=["ew-tec"], without_cases=["ew-tec"])
    assert cli.main(["eval", "--set", "management"]) == 0
    assert harness.evaluated == []


@pytest.mark.req("REQ-041")
def test_req041_an_unset_ai_provider_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real_factory = cli._turn_factory
    harness = Harness(monkeypatch, tenants=["code-invention"])
    monkeypatch.setattr(cli, "_turn_factory", real_factory)
    monkeypatch.setattr(Settings, "ai_provider", None)
    assert cli.main(["eval"]) == 1
    assert harness.evaluated == []
    assert "AI_PROVIDER is not set" in capsys.readouterr().err


@pytest.mark.req("REQ-041")
def test_req041_an_empty_ai_small_model_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention"])
    monkeypatch.setattr(Settings, "ai_small_model", "")
    assert cli.main(["eval"]) == 1
    assert harness.evaluated == []
    assert "AI_SMALL_MODEL is not set" in capsys.readouterr().err


@pytest.mark.req("REQ-041")
def test_req041_staging_without_passwords_or_cases_skips_with_exit_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    from aiad.config import Settings as RealSettings

    for name in ("AIAD_OWNER_DB_PASSWORD", "AIAD_WORKER_DB_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    settings = RealSettings(
        aiad_env="staging",
        aiad_app_db_password=SecretStr("app"),
        session_secret=SecretStr("s" * 32),
        _env_file=None,
    )
    with pytest.raises(ValueError):  # the passwords are really missing
        settings.owner_database_url()

    def no_engine(*_a: object) -> object:
        raise AssertionError("a run without cases opens no engine")

    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "SYNTHETIC_CASES", tmp_path / "missing")
    monkeypatch.setattr(cli, "create_async_engine", no_engine)
    monkeypatch.setattr(cli, "create_worker_engine", no_engine)
    assert cli.main(["eval"]) == 0
    assert "eval skipped" in capsys.readouterr().out


@pytest.mark.req("REQ-041")
def test_req041_missing_case_files_skip_with_a_warning_and_exit_0(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention"])

    def missing(_dir: object, _limit: int | None) -> list[Case]:
        raise FileNotFoundError("no case files (*.yaml) in /nowhere")

    monkeypatch.setattr(cli, "load_synthetic", missing)
    # the agent is not wired yet: the skip must come before the factory is needed
    monkeypatch.setattr(cli, "_turn_factory", _unwired)
    with caplog.at_level("WARNING", logger="aiad.cli"):
        assert cli.main(["eval"]) == 0
    # evaluate() is the only path that writes app.eval_run rows
    assert harness.evaluated == []
    captured = capsys.readouterr()
    assert "no evaluation cases found, eval skipped" in captured.out
    assert captured.err == ""
    assert "eval skipped" in caplog.text
    assert not harness.owner.disposed and not harness.worker.disposed  # no engine was opened


@pytest.mark.req("REQ-041")
def test_req041_an_invalid_case_file_still_fails_the_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Harness(monkeypatch, tenants=["code-invention"])

    def broken(_dir: object, _limit: int | None) -> list[Case]:
        raise ValueError("case x: unknown kind")

    monkeypatch.setattr(cli, "load_synthetic", broken)
    with pytest.raises(ValueError, match="unknown kind"):
        cli.main(["eval"])


@pytest.mark.req("REQ-041")
def test_req041_the_deploy_call_with_cases_zero_runs_the_full_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = Harness(monkeypatch, tenants=[])
    assert cli.main(["eval", "--cases", "0"]) == 0
    assert harness.loaded == [("eval", "synthetic", None)]


@pytest.mark.req("REQ-041")
def test_req041_the_management_set_runs_for_every_live_tenant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention", "ew-tec"])
    assert cli.main(["eval", "--set", "management"]) == 0
    assert harness.evaluated == [
        ("code-invention", "management"),
        ("ew-tec", "management"),
    ]


@pytest.mark.req("REQ-041")
def test_req041_tenant_narrows_the_management_set(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention", "ew-tec"])
    assert cli.main(["eval", "--set", "management", "--tenant", "ew-tec"]) == 0
    assert harness.evaluated == [("ew-tec", "management")]


@pytest.mark.req("REQ-041")
def test_req041_no_tenant_to_evaluate_returns_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=[])
    assert cli.main(["eval", "--set", "management"]) == 1
    assert harness.evaluated == []
    assert "no tenant to evaluate" in capsys.readouterr().err


@pytest.mark.req("REQ-080")
def test_req080_one_failing_tenant_fails_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention", "ew-tec"], failing=["code-invention"])
    assert cli.main(["eval", "--set", "management"]) == 1
    assert len(harness.evaluated) == 2  # the failing tenant does not stop the others


@pytest.mark.req("REQ-041")
@pytest.mark.parametrize(
    "argv",
    [
        ["eval", "--cases", "-1"],
        ["eval", "--tenant", "ew-tec"],
        ["eval", "--set", "other"],
    ],
)
def test_req041_invalid_eval_arguments_are_rejected(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(argv)
    assert stop.value.code == 2


@pytest.mark.req("REQ-041")
async def test_req041_the_eval_factory_keeps_threads_in_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def fake_build(settings: object, engine: object, **kwargs: Any) -> str:
        seen.update(kwargs)
        return "factory"

    monkeypatch.setattr(cli, "build_turn_factory", fake_build)
    built: Any = cli._turn_factory(Settings(), object())  # type: ignore[arg-type]
    assert built == "factory"
    assert seen["checkpointer_factory"] is cli._memory_saver
    async with cli._memory_saver(TenantContext("eval", "u", ("management",))) as saver:
        assert isinstance(saver, InMemorySaver)


@pytest.mark.req("REQ-040")
async def test_req040_an_eval_turn_writes_nothing_to_the_postgres_checkpointer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    from agent.test_compose import NoAudit, StubGuard, configured, provider
    from aiad.agent import compose
    from aiad.agent.graph import ask

    def boom(*_: Any) -> Any:
        raise AssertionError("the Postgres checkpointer must not open")

    monkeypatch.setattr(compose, "open_checkpointer", boom)
    monkeypatch.setattr(compose, "AuditWriter", NoAudit)
    monkeypatch.setattr(compose, "build_provider", lambda _settings: provider())
    monkeypatch.setattr(cli, "CapGuard", lambda _engine: StubGuard(None))
    engine = create_async_engine("postgresql+psycopg://x@localhost/x")

    turns = cli._turn_factory(configured(), engine)
    assert turns is not None
    async with turns(TenantContext("eval", "u", ("management",))) as turn:
        assert await ask(turn.graph, "Hi", "thread-1") == "Hello."
    await engine.dispose()


class _NoOwnerSettings(Settings):
    """What the api container has on Staging: no owner password."""

    def owner_database_url(self) -> str:
        raise ValueError("AIAD_OWNER_DB_PASSWORD must be set when AIAD_ENV is not dev")


@pytest.mark.req("REQ-080")
def test_req080_a_named_tenant_runs_without_the_owner_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # deploy.sh runs this path in the api service; it fails while `_eval` asks for the owner role.
    harness = Harness(monkeypatch, tenants=["code-invention", "ew-tec"])
    monkeypatch.setattr(cli, "get_settings", lambda: _NoOwnerSettings())
    assert cli.main(["eval", "--set", "management", "--tenant", "ew-tec"]) == 0
    assert harness.evaluated == [("ew-tec", "management")]


@pytest.mark.req("REQ-080")
def test_req080_a_named_tenant_without_cases_exits_1_with_the_key_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=[], without_cases=["ew-tec"])
    assert cli.main(["eval", "--set", "management", "--tenant", "ew-tec"]) == 1
    assert harness.evaluated == []
    captured = capsys.readouterr()
    assert captured.err == "no evaluation cases for tenant ew-tec\n"
    assert captured.out == ""


@pytest.mark.req("REQ-080")
def test_req080_live_keys_prints_the_keys_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    Harness(monkeypatch, tenants=["code-invention", "ew-tec"])
    assert cli.main(["tenants", "live-keys"]) == 0
    assert capsys.readouterr().out == "code-invention\new-tec\n"
