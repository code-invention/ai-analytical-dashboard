import base64
import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
import respx
import structlog.testing
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.connectors.hubspot.connector import POST_ALLOWLIST as HUBSPOT_POSTS
from aiad.sync import factories
from aiad.sync.backfill import run_backfill
from aiad.sync.budget import BudgetSnapshot, RequestBudget, budget_for, save_budget
from aiad.sync.credentials import CredentialError, seal
from aiad.sync.factories import (
    FACTORIES,
    ConnectorSetup,
    UnknownSourceError,
    load_excluded_pages,
    make_open_connector,
)
from aiad.sync.hooks import SourceHooks
from aiad.sync.queue import Job, claim, enqueue
from aiad.sync.scheduler import OUTBOX_DISPATCH, build_scheduler, build_schedules
from aiad.sync.worker import ALL_LANES, process
from aiad.tenancy.context import MissingTenantContextError
from aiad.tenancy.worker import run_job
from aiad.worker import build_registry
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import OTHER_TENANT, TENANT, opened, worker_engine  # noqa: F401
from sync.recorder import CallRecorder

pytestmark = pytest.mark.integration
KEY = base64.b64encode(bytes(range(32))).decode()
PRICES = json.dumps(
    {
        "chat-new": {"input_per_1m": 2, "output_per_1m": 10, "released": "2026-03-05"},
        "embed-old": {"input_per_1m": 0.02, "released": "2024-01-25"},
    }
)
SETTINGS = Settings(
    aiad_env="dev",
    credentials_encryption_key=SecretStr(KEY),
    ai_provider="openai",
    openai_base_url="https://example.invalid/v1",
    openai_api_key=SecretStr("test-key"),
    ai_chat_model="chat-new",
    ai_small_model="chat-new",
    ai_embedding_model="embed-old",
    ai_price_table=PRICES,
)
MOCO_FIXTURES = Path(__file__).parents[1] / "connectors" / "moco" / "fixtures"
MOCO_FILES = {
    "/api/v1/users": "users",
    "/api/v1/schedules": "schedules",
    "/api/v1/activities": "activities",
}
NOTION_CONFIG = {"projectsDatabaseId": "a" * 32, "clientsDatabaseId": "b" * 32}
JIRA_CONFIG = {"baseUrl": "https://acme.atlassian.net", "projects": ["SYN"]}
CREDS = {"secret": "s"}  # noqa: S105
MOCO_CONFIG = {"baseUrl": "https://acme.mocoapp.com"}
WIPE = (
    "core.time_entry",
    "core.absence",
    "core.employment_contract",
    "core.team_member",
    "core.team",
    "core.person_identity",
    "core.person",
    "core.task",
    "core.project",
    "app.job",
    "app.sync_run",
    "app.source_budget",
    "app.sync_cursor",
    "app.connector_credential",
    "app.excluded_page",
    "raw.record",
    "app.connector",
)
JOBS = "SELECT dedupe_key FROM app.job WHERE tenant_id = :t AND kind = 'people.match'"


def respond(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path in MOCO_FILES and request.url.params.get("page", "1") == "1":
        data = json.loads((MOCO_FIXTURES / f"{MOCO_FILES[path]}.json").read_text())
        return httpx.Response(200, json=data)
    if path == "/crm/v3/owners":
        owner = {
            "id": "1",
            "email": "owner@example.invalid",
            "firstName": "Ada",
            "lastName": "Test",
        }
        return httpx.Response(200, json={"results": [owner]})
    if path == "/v1/search":
        return httpx.Response(200, json={"results": [], "has_more": False})
    return httpx.Response(200, json=[] if path.startswith("/api/") else {})


@pytest.fixture
def owner(migrated_url: str) -> Iterator[Engine]:  # noqa: F811
    engine = create_engine(migrated_url)

    def wipe() -> None:
        with engine.begin() as conn:
            for table in WIPE:
                conn.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t"), {"t": TENANT})  # noqa: S608

    wipe()
    yield engine
    wipe()
    engine.dispose()


def seed(owner: Engine, source: str, config: dict[str, Any], blob: bytes | None = None) -> None:
    values = {"secret": "synthetic-token", "account": "svc@example.invalid"}
    sealed = blob or seal(base64.b64decode(KEY), TENANT, source, values)
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, :s, CAST(:c AS jsonb))"
            ),
            {"t": TENANT, "s": source, "c": json.dumps(config)},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext)"
                " VALUES (:t, :s, :b)"
            ),
            {"t": TENANT, "s": source, "b": sealed},
        )


async def run(engine: AsyncEngine, kind: str, source: str) -> None:
    handler = build_registry(engine, SETTINGS)[kind]
    job = Job(None, TENANT, "low", kind, {"source": source}, 1, 5, "w")  # type: ignore[arg-type]
    await handler(cast(AsyncSession, None), job)


def rows(owner: Engine, sql: str, **params: Any) -> list[Any]:
    with owner.connect() as conn:
        return list(conn.execute(text(sql), {"t": TENANT, **params}))


@pytest.fixture
def recorder() -> Iterator[CallRecorder]:
    recorder = CallRecorder(respond, allowed_posts={"/v1/search", *HUBSPOT_POSTS})
    with respx.mock(assert_all_called=False) as router:
        recorder.install(router)
        yield recorder


@pytest.mark.req("REQ-007")
@pytest.mark.req("REQ-008")
@pytest.mark.parametrize(
    ("source", "config"),
    [
        ("moco", MOCO_CONFIG),
        ("jira", JIRA_CONFIG),
        ("notion", NOTION_CONFIG),
        ("hubspot", {}),
    ],
)
async def test_req007_req008_backfill_then_incremental_succeed_for_each_source(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    source: str,
    config: dict[str, Any],
) -> None:
    seed(owner, source, config)
    await run(worker_engine, "sync.backfill", source)
    await run(worker_engine, "sync.incremental", source)
    runs = rows(
        owner,
        "SELECT job_type, status FROM app.sync_run"
        " WHERE tenant_id = :t AND source = :s ORDER BY started_at",
        s=source,
    )
    assert [tuple(r) for r in runs] == [("backfill", "success"), ("incremental", "success")]
    assert recorder.calls
    assert {c.method for c in recorder.calls} <= {"GET", "POST"}


@pytest.mark.req("REQ-086")
async def test_req086_moco_default_areas_request_exact_paths_and_map_into_core(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    await run(worker_engine, "sync.backfill", "moco")
    assert {c.url.path for c in recorder.calls} == set(MOCO_FILES)
    assert rows(owner, "SELECT 1 FROM core.person WHERE tenant_id = :t")
    assert rows(owner, "SELECT 1 FROM core.time_entry WHERE tenant_id = :t")


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    ("source", "config"), [("moco", MOCO_CONFIG), ("jira", JIRA_CONFIG), ("hubspot", {})]
)
async def test_req007_a_successful_run_queues_one_people_match_without_duplicates(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    source: str,
    config: dict[str, Any],
) -> None:
    seed(owner, source, config)
    await run(worker_engine, "sync.backfill", source)
    await run(worker_engine, "sync.incremental", source)
    assert [r[0] for r in rows(owner, JOBS)] == [f"people.match:{TENANT}"]


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    ("source", "config", "queued"),
    [
        ("moco", MOCO_CONFIG, 1),
        ("jira", JIRA_CONFIG, 1),
        ("notion", NOTION_CONFIG, 0),
        ("hubspot", {}, 0),
    ],
)
async def test_req007_moco_and_jira_runs_queue_one_aggregate_refresh_without_duplicates(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    source: str,
    config: dict[str, Any],
    queued: int,
) -> None:
    seed(owner, source, config)
    await run(worker_engine, "sync.backfill", source)
    await run(worker_engine, "sync.incremental", source)
    sql = "SELECT dedupe_key, lane FROM app.job WHERE tenant_id = :t AND kind = 'aggregate.refresh'"
    assert [tuple(r) for r in rows(owner, sql)] == [
        (f"aggregate.refresh:{TENANT}", "high")
    ] * queued


@pytest.mark.req("REQ-007")
async def test_req007_a_teamos_run_queues_no_people_match(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "notion", NOTION_CONFIG)
    await run(worker_engine, "sync.backfill", "notion")
    assert not rows(owner, JOBS)


@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-007")
async def test_req006_a_hubspot_backfill_writes_owner_rows_to_raw_and_core(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "hubspot", {})
    await run(worker_engine, "sync.backfill", "hubspot")
    sql = "SELECT entity, source_id FROM raw.record WHERE tenant_id = :t AND source = 'hubspot'"
    assert [tuple(r) for r in rows(owner, sql)] == [("owner", "1")]
    # The page hook maps the owner into core in the same run (AIAD-289).
    sql = "SELECT external_id FROM core.person_identity WHERE tenant_id = :t AND source = 'hubspot'"
    assert [r[0] for r in rows(owner, sql)] == ["1"]


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(
    ("case", "error"),
    [
        ("no-credentials", CredentialError),
        ("undecryptable", CredentialError),
        ("bad-areas", ValueError),
        ("bad-base-url", ValueError),
        ("unknown-source", UnknownSourceError),
    ],
)
async def test_req070_a_bad_setup_fails_closed_and_sends_no_request(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    case: str,
    error: type[Exception],
) -> None:
    source = "unknown" if case == "unknown-source" else "moco"
    if case == "undecryptable":
        seed(owner, "moco", MOCO_CONFIG, blob=b"x" * 40)
    elif case == "bad-areas":
        seed(owner, "moco", {**MOCO_CONFIG, "areas": {"nope": True}})
    elif case == "bad-base-url":
        seed(owner, "moco", {"baseUrl": "https://evil.example.com"})
    with structlog.testing.capture_logs() as logs:
        with pytest.raises(error) as raised:
            await run(worker_engine, "sync.backfill", source)
    assert "synthetic-token" not in str(raised.value)
    assert "synthetic-token" not in str(logs)
    assert not recorder.calls
    runs = rows(owner, "SELECT job_type, status, error FROM app.sync_run WHERE tenant_id = :t")
    assert [tuple(r) for r in runs] == [("backfill", "failed", type(raised.value).__name__)]


@pytest.mark.req("REQ-058")
async def test_req058_an_incremental_without_credentials_records_one_failed_run(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    with pytest.raises(CredentialError):
        await run(worker_engine, "sync.incremental", "moco")
    runs = rows(owner, "SELECT job_type, status, error FROM app.sync_run WHERE tenant_id = :t")
    assert [tuple(r) for r in runs] == [("incremental", "failed", "CredentialError")]
    assert not recorder.calls


@pytest.mark.req("REQ-058")
async def test_req058_a_setup_failure_closes_an_older_running_row_but_not_its_own(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.sync_run (tenant_id, source, job_type)"
                " VALUES (:t, 'moco', 'incremental')"
            ),
            {"t": TENANT},
        )
    with pytest.raises(CredentialError):
        await run(worker_engine, "sync.incremental", "moco")
    runs = rows(owner, "SELECT error FROM app.sync_run WHERE tenant_id = :t ORDER BY started_at")
    assert [r[0] for r in runs] == ["Interrupted", "CredentialError"]


@pytest.mark.req("REQ-058")
async def test_req058_a_successful_run_writes_exactly_one_success_row(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    await run(worker_engine, "sync.incremental", "moco")
    runs = rows(owner, "SELECT status FROM app.sync_run WHERE tenant_id = :t")
    assert [r[0] for r in runs] == ["success"]


@pytest.mark.req("REQ-057")
async def test_req057_teamos_run_without_tenant_context_for_the_loader_stops_before_any_request(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    async def no_tenant() -> frozenset[str]:
        return await load_excluded_pages(worker_engine, "")

    seed(owner, "notion", NOTION_CONFIG)
    budget = RequestBudget(limit=10, window_seconds=60)
    setup = ConnectorSetup(
        "notion", "https://api.notion.com", {"secret": "s"}, budget, NOTION_CONFIG, no_tenant
    )
    async with FACTORIES["notion"](setup) as connector:
        with pytest.raises(MissingTenantContextError):
            await run_backfill(worker_engine, TENANT, "notion", opened(connector))
    assert not recorder.calls
    runs = rows(owner, "SELECT status, error FROM app.sync_run WHERE tenant_id = :t")
    assert [tuple(r) for r in runs] == [("failed", "MissingTenantContextError")]


@pytest.mark.req("REQ-057")
async def test_req057_teamos_excluded_loader_reads_the_tenant_list_and_empty_is_valid(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    assert await load_excluded_pages(worker_engine, TENANT) == frozenset()
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO app.excluded_page (tenant_id, page_id) VALUES (:t, :p)"),
            {"t": TENANT, "p": "c" * 32},
        )
    assert await load_excluded_pages(worker_engine, TENANT) == {"c" * 32}


@pytest.mark.req("REQ-011")
async def test_req011_backfill_and_incremental_handlers_share_one_budget(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    built: list[RequestBudget] = []

    def counting(*args: Any, **kwargs: Any) -> RequestBudget:
        built.append(budget_for(*args, **kwargs))
        return built[-1]

    monkeypatch.setattr("aiad.sync.factories.budget_for", counting)
    seed(owner, "moco", MOCO_CONFIG)
    registry = build_registry(worker_engine, SETTINGS)
    for kind in ("sync.backfill", "sync.incremental"):
        job = Job(None, TENANT, "low", kind, {"source": "moco"}, 1, 5, "w")  # type: ignore[arg-type]
        await registry[kind](cast(AsyncSession, None), job)
    assert len(built) == 1


@pytest.mark.req("REQ-007")
async def test_req007_a_failing_run_end_keeps_the_cursor_fails_the_run_and_queues_nothing(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def boom(session: AsyncSession, tenant_id: str) -> None:
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr("aiad.sync.hooks.HOOKS", {"moco": SourceHooks(after_run=boom)})
    seed(owner, "moco", MOCO_CONFIG)
    with pytest.raises(RuntimeError):
        await run(worker_engine, "sync.backfill", "moco")
    runs = rows(owner, "SELECT status, error FROM app.sync_run WHERE tenant_id = :t")
    assert [tuple(r) for r in runs] == [("failed", "RuntimeError")]
    assert rows(owner, "SELECT 1 FROM app.sync_cursor WHERE tenant_id = :t")
    assert not rows(owner, JOBS)


@pytest.mark.req("REQ-070")
async def test_req070_a_bad_setup_in_the_worker_records_only_the_error_class(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "moco", {"baseUrl": "https://evil.example.com"})
    registry = build_registry(worker_engine, SETTINGS)

    async def queue(session: AsyncSession) -> None:
        await enqueue(session, TENANT, "sync.backfill", "low", payload={"source": "moco"})

    await run_job(worker_engine, TENANT, queue)
    job = await claim(worker_engine, "w", ALL_LANES, timedelta(minutes=5))
    assert job is not None
    with structlog.testing.capture_logs() as logs:
        await process(worker_engine, registry, job, timedelta(minutes=5))
    assert [r[0] for r in rows(owner, "SELECT last_error FROM app.job WHERE tenant_id = :t")] == [
        "InvalidBaseUrlError"
    ]
    assert "evil.example.com" not in str(logs)
    assert not recorder.calls


def _setup(
    source: str,
    config: dict[str, Any],
    credentials: dict[str, str],
    *,
    for_sync: bool = True,
) -> ConnectorSetup:
    base = {
        "moco": "acme.mocoapp.com",
        "jira": "acme.atlassian.net",
        "notion": "api.notion.com",
        "hubspot": "api.hubapi.com",
    }
    budget = RequestBudget(limit=10, window_seconds=60)

    async def no_pages() -> frozenset[str]:
        return frozenset()

    return ConnectorSetup(
        source, f"https://{base[source]}", credentials, budget, config, no_pages, for_sync
    )


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(
    ("source", "config", "credentials", "error"),
    [
        ("moco", {}, {"account": "a"}, CredentialError),
        ("jira", {}, {"secret": "s"}, CredentialError),
        ("jira", {"projects": "SYN"}, {"secret": "s", "account": "a"}, ValueError),
        ("jira", {"sprintField": 1}, {"secret": "s", "account": "a"}, ValueError),
        ("notion", {}, {"secret": "s"}, ValueError),
        ("hubspot", {}, {"account": "a"}, CredentialError),
    ],
)
async def test_req070_a_factory_rejects_a_bad_setup_before_any_client_exists(
    source: str, config: dict[str, Any], credentials: dict[str, str], error: type[Exception]
) -> None:
    with pytest.raises(error):
        async with FACTORIES[source](_setup(source, config, credentials)):
            pass


@pytest.mark.req("REQ-006")
async def test_req006_hubspot_requests_carry_the_bearer_token_and_refuse_other_posts(
    recorder: CallRecorder,
) -> None:
    async with FACTORIES["hubspot"](_setup("hubspot", {}, CREDS)) as connector:
        assert [p async for p in connector.backfill(None)]
        client = connector._client  # type: ignore[attr-defined]
        with pytest.raises(Exception, match="allow"):
            await client.request("POST", "/crm/v3/objects/contacts/search", json={})
    assert recorder.calls
    assert {c.headers["Authorization"] for c in recorder.calls} == {"Bearer s"}
    assert all(c.url.path != "/crm/v3/objects/contacts/search" for c in recorder.calls)


@pytest.mark.req("REQ-070")
async def test_req070_notion_without_a_loader_is_rejected() -> None:
    setup = replace(_setup("notion", NOTION_CONFIG, CREDS), load_excluded=None)
    with pytest.raises(ValueError, match="loader"):
        async with FACTORIES["notion"](setup):
            pass


@pytest.mark.req("REQ-005")
async def test_req005_notion_sync_opens_with_only_the_projects_database() -> None:
    config = {"projectsDatabaseId": "a" * 32}
    async with FACTORIES["notion"](_setup("notion", config, CREDS)) as connector:
        assert connector is not None


@pytest.mark.req("REQ-070")
async def test_req070_notion_test_connection_opens_without_database_ids() -> None:
    async with FACTORIES["notion"](_setup("notion", {}, CREDS, for_sync=False)) as connector:
        assert connector is not None


@pytest.mark.req("REQ-070")
async def test_req070_without_a_configured_key_the_job_fails_before_reading_anything(
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    open_connector = make_open_connector(worker_engine, Settings(aiad_env="dev"))
    with pytest.raises(CredentialError):
        async with open_connector(TENANT, "moco"):
            pass


@pytest.mark.req("REQ-086")
async def test_req086_moco_with_every_area_off_clears_the_stale_cursor_and_finishes(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    areas = {
        name: False
        for name in (
            "users",
            "absences",
            "time_entries",
            "employments",
            "clients",
            "projects",
            "invoices",
            "planned_billing",
            "cost_rates",
        )
    }
    seed(owner, "moco", {**MOCO_CONFIG, "areas": areas})
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.sync_cursor (tenant_id, source, job_type, cursor_value)"
                " VALUES (:t, 'moco', 'incremental', CAST(:v AS jsonb))"
            ),
            {"t": TENANT, "v": '"user:2"'},
        )
    await run(worker_engine, "sync.incremental", "moco")
    cursor = "SELECT 1 FROM app.sync_cursor WHERE tenant_id = :t AND source = 'moco'"
    assert rows(owner, cursor) == []
    assert [r[0] for r in rows(owner, JOBS)] == [f"people.match:{TENANT}"]
    status = "SELECT status FROM app.sync_run WHERE tenant_id = :t AND source = 'moco'"
    assert [r[0] for r in rows(owner, status)] == ["success"]
    assert not recorder.calls


@pytest.mark.req("REQ-021")
async def test_req021_the_worker_registry_with_valid_ai_settings_starts_the_outbox_dispatch(
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    registry = build_registry(worker_engine, SETTINGS)
    scheduler = build_scheduler(worker_engine, registry, build_schedules(60))
    assert OUTBOX_DISPATCH in [job.id for job in scheduler.get_jobs()]


BUDGET = "SELECT * FROM app.source_budget WHERE tenant_id = :t AND source = 'moco'"
MOCO_OK = httpx.Response(200, json=[])


async def _sync(engine: AsyncEngine, tenant: str, requests: int, **kwargs: Any) -> None:
    open_connector = make_open_connector(engine, SETTINGS, **kwargs)
    async with open_connector(tenant, "moco") as connector:
        for _ in range(requests):
            await connector._client.get("/api/v1/users")  # type: ignore[attr-defined]


@pytest.mark.req("REQ-011")
async def test_req011_closing_the_connector_saves_the_request_count(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    await _sync(worker_engine, TENANT, 3)
    (row,) = rows(owner, BUDGET)
    assert (row.requests_in_window, row.window_limit, row.window_seconds) == (3, 60, 60)


@pytest.mark.req("REQ-011")
async def test_req011_a_429_wait_saves_a_throttled_snapshot_and_throttle_is_rate_limited(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    saved: list[BudgetSnapshot] = []

    async def spy(engine: AsyncEngine, tenant: str, source: str, snap: BudgetSnapshot) -> None:
        saved.append(snap)
        await save_budget(engine, tenant, source, snap)

    monkeypatch.setattr(factories, "save_budget", spy)
    answers = iter([httpx.Response(429, headers={"Retry-After": "1"})])
    recorder = CallRecorder(lambda _: next(answers, MOCO_OK))
    with respx.mock(assert_all_called=False) as router:
        recorder.install(router)
        await _sync(worker_engine, TENANT, 20, monotonic=lambda: 100.0)
    assert any(s.throttled_until is not None for s in saved)
    # The wait start, the wait end and the final save; none per request.
    assert len(saved) == 3


@pytest.mark.req("REQ-011")
async def test_req011_twenty_requests_within_the_interval_save_at_most_twice(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    count = 0

    async def spy(*args: Any) -> None:
        nonlocal count
        count += 1

    monkeypatch.setattr(factories, "save_budget", spy)
    await _sync(worker_engine, TENANT, 20, monotonic=lambda: 100.0)
    assert count == 2


@pytest.mark.req("REQ-011")
async def test_req011_a_failed_budget_save_does_not_fail_the_run(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)

    async def boom(*args: Any) -> None:
        raise RuntimeError("secret-detail")

    monkeypatch.setattr(factories, "save_budget", boom)
    with structlog.testing.capture_logs() as logs:
        await run(worker_engine, "sync.backfill", "moco")
    (status,) = rows(owner, "SELECT status FROM app.sync_run WHERE tenant_id = :t")
    assert status.status == "success"
    failed = [entry for entry in logs if entry["event"] == "budget_save_failed"]
    assert failed
    assert all(entry["error"] == "RuntimeError" for entry in failed)
    assert "secret-detail" not in str(logs)


@pytest.mark.req("REQ-011")
async def test_req011_each_tenant_has_its_own_budget_row(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    sealed = seal(base64.b64decode(KEY), OTHER_TENANT, "moco", {"secret": "s"})
    with owner.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'moco', CAST(:c AS jsonb))"
            ),
            {"t": OTHER_TENANT, "c": json.dumps(MOCO_CONFIG)},
        )
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext)"
                " VALUES (:t, 'moco', :b)"
            ),
            {"t": OTHER_TENANT, "b": sealed},
        )
    try:
        await _sync(worker_engine, TENANT, 2)
        await _sync(worker_engine, OTHER_TENANT, 4)
        assert [r.requests_in_window for r in rows(owner, BUDGET)] == [2]
        other = rows(owner, BUDGET, t=OTHER_TENANT)
        assert [r.requests_in_window for r in other] == [4]
    finally:
        with owner.begin() as conn:
            for table in ("app.source_budget", "app.connector_credential", "app.connector"):
                conn.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t"), {"t": OTHER_TENANT})  # noqa: S608
