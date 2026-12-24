"""Metric definitions: a fixed read-only list for Admin and Management (REQ-020, REQ-019)."""

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.metrics.compiler import METRICS
from aiad.metrics.definitions import DEFINITIONS

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}


def _app(roles: tuple[str, ...]) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo("code-invention", "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, session_lookup=lookup)


def _client(roles: tuple[str, ...]) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=_app(roles)),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


@pytest.mark.req("REQ-019")
def test_req019_list_holds_only_metrics_that_aiad_calculates() -> None:
    assert [d.key for d in DEFINITIONS] == [
        "hours",
        "absence_days",
        "notion_projects",
        "pipeline",
        "open_deals",
        "open_deal_value",
        "deals_by_status",
        "open_tasks",
        "overdue_tasks",
        "task_status",
        "project_overview",
        "delivery_health",
    ]
    for definition in DEFINITIONS:
        sources = METRICS[definition.key].sources
        # A metric that joins apps has the source "apps".
        assert definition.source == (sources[0] if len(sources) == 1 else "apps")


@pytest.mark.req("REQ-020")
def test_req020_each_definition_is_a_short_text() -> None:
    for definition in DEFINITIONS:
        assert 0 < len(definition.text) <= 300, definition.key


@pytest.mark.req("REQ-020")
@pytest.mark.parametrize("roles", [("admin",), ("management",)])
async def test_req020_admin_and_management_read_title_source_and_text(
    roles: tuple[str, ...],
) -> None:
    async with _client(roles) as client:
        response = await client.get("/api/metrics")

    assert response.status_code == 200
    body = response.json()
    assert [m["title"] for m in body] == [
        "Hours",
        "Absence days",
        "Notion projects",
        "Deals",
        "Open deals",
        "Open deal value",
        "Deals by status",
        "Open tasks",
        "Overdue tasks",
        "Tasks by status",
        "Projects across apps",
        "Delivery health",
    ]
    assert [m["source"] for m in body] == [
        "moco",
        "moco",
        "notion",
        *["hubspot"] * 4,
        *["asana"] * 3,
        "apps",
        "jira",
    ]
    # No draft, no version and no approver: the approval step is gone.
    assert all(set(m) == {"key", "title", "source", "definitionText"} for m in body)
    assert body[0]["definitionText"].startswith("All hours that people logged in MOCO")


@pytest.mark.req("REQ-020")
async def test_req020_a_user_without_admin_or_management_cannot_read_the_list() -> None:
    async with _client(("guest",)) as client:
        assert (await client.get("/api/metrics")).status_code == 403


@pytest.mark.req("REQ-020")
async def test_req020_nobody_can_add_a_draft_or_approve_a_definition() -> None:
    async with _client(("admin", "management")) as client:
        draft = await client.post("/api/metrics/hours/versions", json={"text": "Synthetic"})
        approval = await client.post("/api/metrics/hours/versions/1/approve")
        detail = await client.get("/api/metrics/hours")

    assert draft.status_code == 404
    assert approval.status_code == 404
    assert detail.status_code == 404
