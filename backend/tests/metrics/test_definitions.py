"""Metric definitions: drafts by Admin, approval by Management, seed drafts (REQ-020, REQ-019)."""

import importlib.util
import json
from collections.abc import AsyncIterator, Iterator
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from aiad.metrics.definitions import (
    _APPROVE,
    METRIC_KEYS,
    ConflictError,
    Version,
    add_draft,
    approve,
    summarize,
)
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.deps import get_tenant_session
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_COOKIES = {SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN}
_HEADERS = {"Origin": "http://test", CSRF_HEADER: _TOKEN}
A, B = "code-invention", "ew-tec"
ADMIN, MANAGEMENT = ("admin",), ("management",)
NEW_TEXT = "Synthetic definition: billable hours divided by booked hours."
MIGRATION = Path(__file__).resolve().parents[2] / "migrations/versions/0016_metric_definition.py"


def _app(
    engine: AsyncEngine | None = None,
    tenant: str = A,
    roles: tuple[str, ...] = ADMIN,
    user: str = "u-1",
) -> FastAPI:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, user, roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, engine=engine, session_lookup=lookup)


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies=_COOKIES,
        headers=_HEADERS,
    )


def _v(version: int, status: str, approved: bool = False) -> Version:
    when = datetime(2026, 1, 1, tzinfo=UTC)
    return Version(
        "revenue",
        version,
        "Synthetic",
        status,
        "u-1",
        when,
        "u-2" if approved else None,
        when if approved else None,
        "Synthetic Approver" if approved else None,
    )


@pytest.fixture
async def app_engine(migrated_url: str, reset_rows: None) -> AsyncIterator[AsyncEngine]:  # noqa: F811
    engine = create_async_engine(
        role_url(migrated_url, "aiad_app", "AIAD_APP_DB_PASSWORD"), pool_size=1
    )
    yield engine
    await engine.dispose()


@pytest.fixture
def reset_rows(migrated_url: str) -> Iterator[None]:  # noqa: F811
    """Return the seed drafts to their migrated state; only this suite changes the rows."""
    yield
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM app.metric_definition WHERE version > 1"))
        conn.execute(
            text(
                "UPDATE app.metric_definition SET status = 'draft', approver = NULL,"
                " approved_at = NULL"
            )
        )
    engine.dispose()


@pytest.fixture
def approver(migrated_url: str) -> Iterator[str]:  # noqa: F811
    """A synthetic user of tenant A; the id is the approver text the API stores."""
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        user_id = conn.execute(
            text(
                "INSERT INTO app.user_account (tenant_id, entra_object_id, display_name, email,"
                " roles) VALUES (:t, 'synthetic-approver-oid', 'Synthetic Approver',"
                " 'approver@example.invalid', ARRAY['management']) RETURNING user_id::text"
            ),
            {"t": A},
        ).scalar_one()
    yield str(user_id)
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM app.user_account WHERE entra_object_id = 'synthetic-approver-oid'")
        )
    engine.dispose()


async def _draft(client: httpx.AsyncClient, key: str, body: str = NEW_TEXT) -> httpx.Response:
    return await client.post(f"/api/metrics/{key}/versions", json={"definitionText": body})


async def _approve(client: httpx.AsyncClient, key: str, version: int) -> httpx.Response:
    return await client.post(f"/api/metrics/{key}/versions/{version}/approve")


# --- no database ---


@pytest.mark.req("REQ-019")
def test_req019_seed_drafts_cover_the_nine_metrics_and_state_the_view_limits() -> None:
    spec = importlib.util.spec_from_file_location("migration_0016", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    drafts: dict[str, str] = module._DRAFTS
    assert tuple(drafts) == METRIC_KEYS
    assert len(set(METRIC_KEYS)) == 9
    assert all(text and "'" not in text for text in drafts.values())
    assert "holidays" in drafts["utilization"] and "5-day week" in drafts["utilization"]
    assert "hours only" in drafts["budget_burn"]


@pytest.mark.req("REQ-019")
def test_req019_metric_without_an_approved_version_is_labelled_draft() -> None:
    summary = summarize("revenue", [_v(2, "draft"), _v(1, "draft")])
    assert (summary["definition_status"], summary["version"]) == ("draft", 2)


@pytest.mark.req("REQ-020")
def test_req020_highest_approved_version_stays_in_use_while_a_draft_is_pending() -> None:
    summary = summarize(
        "revenue", [_v(3, "draft"), _v(2, "approved", True), _v(1, "approved", True)]
    )
    assert summary["definition_status"] == "approved"
    assert (summary["version"], summary["latestVersion"], summary["pendingDraft"]) == (2, 3, True)


@pytest.mark.req("REQ-020")
async def test_req020_roles_decide_who_reads_drafts_and_approves() -> None:
    reads = ["/api/metrics", "/api/metrics/revenue"]
    async with _client(_app(roles=("guest",))) as client:
        assert [(await client.get(u)).status_code for u in reads] == [403, 403]
    async with _client(_app(roles=MANAGEMENT)) as client:
        assert (await _draft(client, "revenue")).status_code == 403
    async with _client(_app(roles=ADMIN)) as client:
        assert (await _approve(client, "revenue", 1)).status_code == 403


@pytest.mark.req("REQ-020")
def test_req020_version_and_summary_serialise_to_json_with_iso_dates() -> None:
    version = _v(2, "approved", True)
    body = json.loads(json.dumps(version.to_json()))
    assert body["createdAt"] == "2026-01-01T00:00:00+00:00"
    assert (body["approvedBy"], body["approvedAt"]) == ("u-2", "2026-01-01T00:00:00+00:00")
    summary = json.loads(json.dumps(summarize("revenue", [version])))
    assert summary["approvedAt"] == "2026-01-01T00:00:00+00:00"
    draft = json.loads(json.dumps(_v(1, "draft").to_json()))
    assert draft["approvedAt"] is None


@pytest.mark.req("REQ-020")
def test_req020_version_and_summary_carry_the_approver_name_and_null_for_a_draft() -> None:
    approved, draft = _v(2, "approved", True), _v(1, "draft")
    assert approved.to_json()["approverName"] == "Synthetic Approver"
    assert summarize("revenue", [approved, draft])["approverName"] == "Synthetic Approver"
    assert (draft.to_json()["approverName"], summarize("revenue", [draft])["approverName"]) == (
        None,
        None,
    )
    assert summarize("revenue", [])["approverName"] is None


@pytest.mark.req("REQ-019")
def test_req019_key_without_stored_version_is_a_draft_with_no_text() -> None:
    summary = summarize("pipeline", [])
    assert (summary["key"], summary["definition_status"]) == ("pipeline", "draft")
    assert (summary["version"], summary["definitionText"], summary["pendingDraft"]) == (
        None,
        None,
        False,
    )


async def _empty_session() -> AsyncIterator[Any]:
    session = MagicMock()
    session.execute = AsyncMock(return_value=MagicMock(all=lambda: []))
    yield session


@pytest.mark.req("REQ-019")
async def test_req019_new_tenant_without_seed_rows_lists_all_nine_metrics_as_draft() -> None:
    app = _app(roles=MANAGEMENT)
    app.dependency_overrides[get_tenant_session] = _empty_session
    async with _client(app) as client:
        listed = (await client.get("/api/metrics")).json()
        one = await client.get("/api/metrics/revenue")
        unknown = await client.get("/api/metrics/nope")
    assert [m["key"] for m in listed] == list(METRIC_KEYS)
    assert {m["definition_status"] for m in listed} == {"draft"}
    assert one.status_code == 200
    assert (one.json()["definition_status"], one.json()["versions"]) == ("draft", [])
    assert unknown.status_code == 404


# --- API with a database ---


@pytest.mark.integration
@pytest.mark.req("REQ-019")
@pytest.mark.parametrize("roles", [ADMIN, MANAGEMENT])
async def test_req019_list_returns_nine_draft_metrics_for_admin_and_management(
    app_engine: AsyncEngine, roles: tuple[str, ...]
) -> None:
    async with _client(_app(app_engine, roles=roles)) as client:
        response = await client.get("/api/metrics")
    metrics = response.json()
    assert [m["key"] for m in metrics] == list(METRIC_KEYS)
    assert {m["definition_status"] for m in metrics} == {"draft"}
    assert all(m["version"] == 1 and m["approvedBy"] is None for m in metrics)
    assert all(m["approverName"] is None for m in metrics)  # drafts and seed rows
    compare = {m["key"]: m["supportsCompare"] for m in metrics}
    assert compare["billable_ratio"] is True  # a time axis
    assert compare["pipeline"] is False and compare["delivery_health"] is False  # snapshots
    assert compare["revenue"] is False  # not built yet


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_management_approval_saves_approver_date_and_version(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-2")) as client:
        approved = await _approve(client, "utilization", 1)
        detail = (await client.get("/api/metrics/utilization")).json()
    body = approved.json()
    assert approved.status_code == 200
    assert (body["status"], body["version"], body["approvedBy"]) == ("approved", 1, "u-2")
    assert body["approvedAt"]
    assert detail["definition_status"] == "approved"
    assert (detail["approvedBy"], detail["approvedAt"]) == ("u-2", body["approvedAt"])
    assert [v["status"] for v in detail["versions"]] == ["approved"]
    # "u-2" has no app.user_account row: the name is null and the request still succeeds.
    assert (body["approverName"], detail["approverName"]) == (None, None)


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_approver_display_name_comes_from_the_user_account_of_the_tenant(
    app_engine: AsyncEngine, approver: str
) -> None:
    async with _client(_app(app_engine, roles=MANAGEMENT, user=approver)) as client:
        approved = (await _approve(client, "utilization", 1)).json()
        listed = {m["key"]: m for m in (await client.get("/api/metrics")).json()}
        detail = (await client.get("/api/metrics/utilization")).json()
    assert (approved["approvedBy"], approved["approverName"]) == (approver, "Synthetic Approver")
    assert (listed["utilization"]["approvedBy"], listed["utilization"]["approverName"]) == (
        approver,
        "Synthetic Approver",
    )
    assert detail["approverName"] == "Synthetic Approver"
    assert [v["approverName"] for v in detail["versions"]] == ["Synthetic Approver"]
    assert listed["revenue"]["approverName"] is None


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_admin_edit_adds_a_draft_and_the_approved_version_stays_in_use(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-2")) as client:
        await _approve(client, "billable_ratio", 1)
    async with _client(_app(app_engine, roles=ADMIN)) as client:
        created = await _draft(client, "billable_ratio")
        detail = (await client.get("/api/metrics/billable_ratio")).json()
    assert created.status_code == 201
    assert (created.json()["version"], created.json()["status"]) == (2, "draft")
    assert detail["definition_status"] == "approved"
    assert (detail["version"], detail["latestVersion"], detail["pendingDraft"]) == (1, 2, True)
    assert [v["version"] for v in detail["versions"]] == [2, 1]

    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-3")) as client:
        await _approve(client, "billable_ratio", 2)
        after = (await client.get("/api/metrics/billable_ratio")).json()
    assert (after["version"], after["definitionText"], after["approvedBy"]) == (2, NEW_TEXT, "u-3")


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_a_version_is_approved_once_and_never_behind_a_newer_approval(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, roles=ADMIN)) as client:
        await _draft(client, "revenue")
        await _draft(client, "revenue")
    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-2")) as client:
        assert (await _approve(client, "revenue", 3)).status_code == 200
        assert (await _approve(client, "revenue", 3)).status_code == 409
        assert (await _approve(client, "revenue", 2)).status_code == 409
        assert (await _approve(client, "revenue", 9)).status_code == 404
        detail = (await client.get("/api/metrics/revenue")).json()
    assert [v["status"] for v in detail["versions"]] == ["approved", "draft", "draft"]


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_unknown_metric_is_404_and_a_bad_draft_is_422(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, roles=ADMIN)) as client:
        assert (await client.get("/api/metrics/nope")).status_code == 404
        assert (await _draft(client, "nope")).status_code == 404
        assert (await _draft(client, "revenue", "")).status_code == 422
        assert (await _draft(client, "revenue", "x" * 4001)).status_code == 422
        extra_field = await client.post(
            "/api/metrics/revenue/versions", json={"definitionText": "x", "a": 1}
        )
        assert extra_field.status_code == 422
        assert len((await client.get("/api/metrics/revenue")).json()["versions"]) == 1
    async with _client(_app(app_engine, roles=MANAGEMENT)) as client:
        assert (await _approve(client, "nope", 1)).status_code == 404


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_one_tenant_cannot_see_or_approve_the_definitions_of_another(
    app_engine: AsyncEngine, approver: str
) -> None:
    async with _client(_app(app_engine, A, MANAGEMENT, approver)) as client:
        await _approve(client, "pipeline", 1)
    async with _client(_app(app_engine, B, ADMIN)) as client:
        await _draft(client, "pipeline")
        mine = (await client.get("/api/metrics/pipeline")).json()
    assert mine["definition_status"] == "draft"
    assert [v["version"] for v in mine["versions"]] == [2, 1]
    async with _client(_app(app_engine, A, ADMIN)) as client:
        theirs = (await client.get("/api/metrics/pipeline")).json()
    assert (theirs["definition_status"], len(theirs["versions"])) == ("approved", 1)
    assert theirs["approverName"] == "Synthetic Approver"
    async with _client(_app(app_engine, B, MANAGEMENT)) as client:
        listed_b = (await client.get("/api/metrics")).json()
    assert "Synthetic Approver" not in json.dumps(listed_b)
    assert next(m for m in listed_b if m["key"] == "pipeline")["approverName"] is None


async def _count(session: AsyncSession, sql: str) -> list[Any]:
    return list((await session.execute(text(sql))).all())


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_database_rejects_writes_by_the_wrong_role_or_of_the_wrong_columns(
    app_engine: AsyncEngine,
) -> None:
    insert = (
        "INSERT INTO app.metric_definition (tenant_id, key, version, text, status, created_by)"
        " VALUES ('code-invention', 'revenue', 2, 'Synthetic', '{status}', '{user}')"
    )
    admin = TenantContext(A, "u-1", ADMIN)
    management = TenantContext(A, "u-2", MANAGEMENT)

    # Management cannot add a version; an Admin cannot add an approved one or use another user.
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, management) as session:
            await session.execute(text(insert.format(status="draft", user="u-2")))
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, admin) as session:
            await session.execute(text(insert.format(status="approved", user="u-1")))
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, admin) as session:
            await session.execute(text(insert.format(status="draft", user="u-9")))

    # An Admin cannot approve (RLS hides the row from the update), and no role can edit the text.
    approve = (
        "UPDATE app.metric_definition SET status = 'approved', approver = 'u-1',"
        " approved_at = now() WHERE key = 'revenue' RETURNING 1"
    )
    async with tenant_session(app_engine, admin) as session:
        assert await _count(session, approve) == []
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, management) as session:
            await session.execute(text("UPDATE app.metric_definition SET text = 'Changed'"))
    # Management cannot approve in the name of someone else, or delete a row.
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, management) as session:
            await session.execute(text(approve))  # approver u-1, session user u-2
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, management) as session:
            await session.execute(text("DELETE FROM app.metric_definition"))
    async with tenant_session(app_engine, admin) as session:
        rows = await _count(session, "SELECT status FROM app.metric_definition WHERE version = 1")
    assert {r[0] for r in rows} == {"draft"}


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_a_user_cannot_approve_the_version_they_created(
    app_engine: AsyncEngine,
) -> None:
    both = ("admin", "management")
    async with _client(_app(app_engine, roles=both, user="u-1")) as client:
        created = await _draft(client, "pipeline")
        assert created.status_code == 201
        refused = await _approve(client, "pipeline", 2)
        assert refused.status_code == 403
        assert "created" in refused.json()["detail"]
        # The check is in the database too: the same session cannot approve by direct UPDATE.
    direct = (
        "UPDATE app.metric_definition SET status = 'approved', approver = 'u-1',"
        " approved_at = now() WHERE key = 'pipeline' AND version = 2"
    )
    with pytest.raises(DBAPIError):
        async with tenant_session(app_engine, TenantContext(A, "u-1", both)) as session:
            await session.execute(text(direct))
    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-2")) as client:
        approved = await _approve(client, "pipeline", 2)
        detail = (await client.get("/api/metrics/pipeline")).json()
    assert approved.status_code == 200
    assert (detail["version"], detail["approvedBy"]) == (2, "u-2")


class _Nested:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *_: object) -> bool:
        return False


@pytest.mark.req("REQ-020")
async def test_req020_two_drafts_racing_for_one_version_number_give_a_conflict() -> None:
    session = MagicMock()
    session.begin_nested = lambda: _Nested()
    session.execute = AsyncMock(side_effect=IntegrityError("insert", {}, Exception("duplicate")))
    with pytest.raises(ConflictError, match="Retry"):
        await add_draft(session, A, "u-1", "revenue", "Synthetic")


@pytest.mark.req("REQ-020")
async def test_req020_approve_update_that_matches_no_row_gives_a_conflict() -> None:
    listed = MagicMock(all=lambda: [MagicMock(_mapping=asdict(_v(2, "draft")))])
    lost_race = MagicMock(first=lambda: None)
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[listed, lost_race])
    with pytest.raises(ConflictError, match="changed meanwhile"):
        await approve(session, A, "u-2", "revenue", 2)


@pytest.mark.integration
@pytest.mark.req("REQ-020")
async def test_req020_database_update_refuses_a_draft_behind_a_newer_approved_version(
    app_engine: AsyncEngine,
) -> None:
    async with _client(_app(app_engine, roles=ADMIN)) as client:
        await _draft(client, "delivery_health")
        await _draft(client, "delivery_health")
    async with _client(_app(app_engine, roles=MANAGEMENT, user="u-2")) as client:
        assert (await _approve(client, "delivery_health", 3)).status_code == 200
        behind = await _approve(client, "delivery_health", 2)
    assert behind.status_code == 409
    # The Python pre-check is skipped here: the UPDATE guard alone must match no row.
    async with tenant_session(app_engine, TenantContext(A, "u-2", MANAGEMENT)) as session:
        result = await session.execute(
            _APPROVE, {"tenant_id": A, "user_id": "u-2", "key": "delivery_health", "version": 2}
        )
        assert result.first() is None
