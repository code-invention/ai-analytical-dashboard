"""The worker service of deploy/compose.yaml: its database role and AI turn limits (AIAD-312)."""

from pathlib import Path
from typing import Any, cast

import pytest
import yaml  # type: ignore[import-untyped]

COMPOSE = Path(__file__).resolve().parents[2] / "deploy" / "compose.yaml"
LIMITS = ("AI_ANSWER_TIMEOUT_SECONDS", "AI_SQL_TIMEOUT_MS", "AI_SQL_ROW_CAP", "AI_MAX_TOOL_CALLS")


@pytest.fixture(scope="module")
def services() -> dict[str, Any]:
    return cast(dict[str, Any], yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"])


def env(services: dict[str, Any], name: str) -> dict[str, Any]:
    return cast(dict[str, Any], services[name]["environment"])


@pytest.mark.req("REQ-067")
def test_req067_the_worker_gets_the_app_role_password(services: dict[str, Any]) -> None:
    assert env(services, "worker")["AIAD_APP_DB_PASSWORD"] == "${AIAD_APP_DB_PASSWORD}"  # noqa: S105


@pytest.mark.req("REQ-072")
@pytest.mark.parametrize("name", LIMITS)
def test_req072_the_worker_and_the_api_share_each_ai_turn_limit(
    services: dict[str, Any], name: str
) -> None:
    assert env(services, "worker")[name] == env(services, "api")[name]


@pytest.mark.req("REQ-068")
def test_req068_only_the_api_holds_the_session_secret(services: dict[str, Any]) -> None:
    assert "SESSION_SECRET" in env(services, "api")
    assert "SESSION_SECRET" not in env(services, "worker")


@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("name", ["api", "worker", "web"])
def test_req067_no_application_service_gets_the_owner_password(
    services: dict[str, Any], name: str
) -> None:
    assert "AIAD_OWNER_DB_PASSWORD" not in env(services, name)


@pytest.mark.req("REQ-096")
@pytest.mark.parametrize("service", ["api", "worker"])
@pytest.mark.parametrize(
    "name", ["NOTION_OAUTH_CLIENT_ID", "NOTION_OAUTH_CLIENT_SECRET", "NOTION_OAUTH_REDIRECT_URI"]
)
def test_req096_the_api_and_the_worker_get_each_notion_oauth_setting_empty_when_unset(
    services: dict[str, Any], service: str, name: str
) -> None:
    assert env(services, service)[name] == "${" + name + ":-}"
