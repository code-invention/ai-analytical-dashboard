import copy
import json
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr, ValidationError

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.dashboards.generate import SCHEMA_PATH, TYPES_PATH, render_schema, render_types
from aiad.dashboards.spec import WidgetSpec
from aiad.main import create_app

VALID: dict[str, Any] = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Billable hours",
    "query": {
        "metric": "billable_hours",
        "dimensions": ["client"],
        "filters": {"client": ["acme", "globex"], "active": True},
        "time_range": "last_30_days",
        "compare_to": "previous_period",
        "target": 1200.5,
    },
    "options": {"unit": "h"},
    "layout": {"w": 4, "h": 2},
}


def _with(**changes: Any) -> dict[str, Any]:
    spec = copy.deepcopy(VALID)
    spec.update(changes)
    return spec


@pytest.mark.req("REQ-024")
def test_valid_spec_is_accepted() -> None:
    spec = WidgetSpec.model_validate(VALID)
    assert spec.type == "kpi"
    assert spec.query.target == 1200.5


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize("kind", ["kpi", "line", "bar", "table", "area", "donut"])
def test_every_widget_type_is_accepted(kind: str) -> None:
    query = {"dataset": "123e4567-e89b-12d3-a456-426614174000", "dimensions": ["month"]}
    assert WidgetSpec.model_validate(_with(type=kind, query=query)).type == kind


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    "bad",
    [
        _with(spec_version=2),
        _with(type="pie"),
        _with(title=""),
        _with(title="x" * 201),
        _with(sql="SELECT 1"),
        _with(query={"metric": "m", "sql": "SELECT 1"}),
        _with(query={"metric": "revenue; DROP TABLE users"}),
        _with(query={"metric": "m", "dimensions": ["a b"]}),
        _with(query={"metric": "m", "filters": {"a": {"nested": 1}}}),
        _with(query={}),
        _with(query={"metric": "m", "dataset": "123e4567-e89b-12d3-a456-426614174000"}),
        _with(layout={"w": 13}),
        _with(layout={"h": 0}),
        _with(layout={"h": 10**30}),
        _with(query={"metric": "m", "filters": {"a": float("nan")}}),
        _with(options={"a": float("inf")}),
        _with(type="bar", query={"metric": "m", "target": 5}),
        _with(type="line", query={"metric": "m", "compare_to": "previous_period"}),
        _with(query={"ai_query": True, "sql": "SELECT 1"}),
        _with(query={"ai_query": True, "metric": "m"}),
        _with(query={"ai_query": False}),
        _with(query={"ai_query": True, "dimensions": ["client"]}),
        _with(query={"ai_query": True, "filters": {"client": "acme"}}),
        _with(query={"ai_query": True, "time_range": "last_30_days"}),
        _with(query={"ai_query": True, "target": 5}),
        _with(type="bar", query={"metric": "m"}, options={"stacked": "yes"}),
        _with(type="bar", query={"metric": "m"}, options={"horizontal": 1}),
    ],
)
def test_invalid_spec_is_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        WidgetSpec.model_validate(bad)


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize("kind", ["kpi", "line", "bar", "table", "area", "donut"])
def test_a_widget_on_an_ai_query_holds_only_the_marker(kind: str) -> None:
    spec = WidgetSpec.model_validate(_with(type=kind, query={"ai_query": True}))

    assert spec.query.model_dump(exclude_defaults=True) == {"ai_query": True}


@pytest.mark.req("REQ-024")
def test_a_bar_takes_the_stacked_and_horizontal_options() -> None:
    options = {"stacked": True, "horizontal": False}
    spec = WidgetSpec.model_validate(_with(type="bar", query={"metric": "m"}, options=options))

    assert spec.options == options


@pytest.mark.req("REQ-034")
def test_kpi_keeps_comparison_period_and_target() -> None:
    query = WidgetSpec.model_validate(VALID).query
    assert (query.compare_to, query.target) == ("previous_period", 1200.5)


async def _signed_in(_hash: bytes) -> SessionInfo:
    return SessionInfo("code-invention", "u-1", ("management",))


_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))


def _app() -> FastAPI:
    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, session_lookup=_signed_in)


COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}


async def _post(body: Any) -> httpx.Response:
    app = _app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies=COOKIES, headers=HEADERS
    ) as client:
        return await client.post("/api/widgets/validate", json=body)


@pytest.mark.req("REQ-024")
async def test_validate_endpoint_returns_204_for_a_valid_spec() -> None:
    response = await _post(VALID)
    assert response.status_code == 204


@pytest.mark.req("REQ-024")
async def test_validate_endpoint_returns_422_problem_details_without_echoing_input() -> None:
    response = await _post(_with(type="pie", title="secret-title-value"))
    body = response.json()
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    assert body["status"] == 422
    assert body["instance"] == "/api/widgets/validate"
    assert ["body", "type"] in [e["loc"] for e in body["errors"]]
    assert "secret-title-value" not in response.text


@pytest.mark.req("REQ-024")
async def test_validate_endpoint_returns_422_for_a_body_that_is_not_an_object() -> None:
    assert (await _post([1, 2])).status_code == 422


@pytest.mark.req("REQ-024")
def test_generated_files_are_not_stale() -> None:
    # Fix: cd backend && uv run python -m aiad.dashboards.generate
    assert SCHEMA_PATH.read_text(encoding="utf-8") == render_schema()
    assert TYPES_PATH.read_text(encoding="utf-8") == render_types()


@pytest.mark.req("REQ-024")
async def test_validate_endpoint_returns_422_for_a_raw_nan_target() -> None:
    app = _app()
    transport = httpx.ASGITransport(app=app)
    raw = b'{"spec_version":1,"type":"kpi","title":"t","query":{"metric":"m","target":NaN}}'
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", cookies=COOKIES, headers=HEADERS
    ) as client:
        response = await client.post(
            "/api/widgets/validate", content=raw, headers={"content-type": "application/json"}
        )
    assert response.status_code == 422


@pytest.mark.req("REQ-024")
def test_schema_closes_pattern_property_objects() -> None:
    schema = json.loads(render_schema())
    filters = schema["$defs"]["WidgetQuery"]["properties"]["filters"]
    for node in (filters, schema["properties"]["options"]):
        assert node["additionalProperties"] is False
