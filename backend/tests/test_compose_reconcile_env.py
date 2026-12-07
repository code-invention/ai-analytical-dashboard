from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]

COMPOSE = Path(__file__).resolve().parents[2] / "deploy" / "compose.yaml"


@pytest.mark.req("REQ-009")
def test_req_009_worker_gets_the_reconcile_guard_setting_with_a_default() -> None:
    compose = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    env = compose["services"]["worker"]["environment"]
    # The default keeps the worker alive on a VM whose .env has no such name yet.
    assert env["RECONCILE_MAX_DELETE_PERCENT"] == "${RECONCILE_MAX_DELETE_PERCENT:-20}"
