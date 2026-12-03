from collections.abc import Sequence
from decimal import Decimal
from typing import Any

import pytest

from aiad import cli
from aiad.eval.cases import Case
from aiad.eval.runner import CaseResult, Report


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
    ai_chat_model = "chat"
    ai_small_model = "small"
    ai_price_table = "{}"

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
        self, monkeypatch: pytest.MonkeyPatch, tenants: Sequence[str], failing: Sequence[str] = ()
    ) -> None:
        self.owner = FakeEngine(tenants)
        self.worker = FakeEngine()
        self.evaluated: list[tuple[str, str]] = []
        self.loaded: list[tuple[str, str, int | None]] = []
        failing_set = set(failing)

        def make_report(tenant: str, set_name: str, passed: bool) -> Report:
            row = CaseResult("c1", False, passed, 10, 1, 1, Decimal(0), "a")
            return Report(tenant, set_name, (row,))  # type: ignore[arg-type]

        async def evaluate(tenant: str, set_name: str, *_rest: Any) -> Report:
            self.evaluated.append((tenant, set_name))
            return make_report(tenant, set_name, tenant not in failing_set)

        def load_synthetic(_dir: object, limit: int | None) -> list[Case]:
            self.loaded.append(("eval", "synthetic", limit))
            return []

        async def load_management(_engine: object, tenant: str, limit: int | None) -> list[Case]:
            self.loaded.append((tenant, "management", limit))
            return []

        monkeypatch.setattr(cli, "get_settings", lambda: Settings())
        monkeypatch.setattr(cli, "create_async_engine", lambda _url: self.owner)
        monkeypatch.setattr(cli, "create_worker_engine", lambda _settings: self.worker)
        monkeypatch.setattr(cli, "build_provider", lambda _settings: object())
        monkeypatch.setattr(cli, "PriceTable", Prices)
        monkeypatch.setattr(cli, "_turn_factory", lambda: object())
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


@pytest.mark.req("REQ-041")
def test_req041_missing_case_files_exit_1_with_a_message_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(monkeypatch, tenants=["code-invention"])

    def missing(_dir: object, _limit: int | None) -> list[Case]:
        raise FileNotFoundError("no case files (*.yaml) in /nowhere")

    monkeypatch.setattr(cli, "load_synthetic", missing)
    assert cli.main(["eval"]) == 1
    assert harness.evaluated == []
    captured = capsys.readouterr()
    assert "no case files" in captured.err
    assert captured.out == ""
    assert harness.owner.disposed and harness.worker.disposed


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
    harness = Harness(monkeypatch, tenants=["code-invention"])
    assert cli.main(["eval", "--set", "management", "--tenant", "unknown"]) == 1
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
def test_req041_the_command_without_an_agent_factory_fails_loudly() -> None:
    with pytest.raises(NotImplementedError):
        cli._turn_factory()
