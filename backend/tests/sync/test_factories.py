import base64
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aiad.config import Settings
from aiad.sync.budget import RequestBudget
from aiad.sync.credentials import CredentialError, seal
from aiad.sync.factories import (
    FACTORIES,
    ConnectorSetup,
    UnknownSourceError,
    load_excluded_pages,
    make_open_connector,
)
from aiad.sync.queue import Job
from aiad.tenancy.context import MissingTenantContextError
from aiad.worker import build_registry
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import TENANT, worker_engine  # noqa: F401
from sync.recorder import CallRecorder

pytestmark = pytest.mark.integration
KEY = base64.b64encode(bytes(range(32))).decode()
SETTINGS = Settings(aiad_env="dev", credentials_encryption_key=SecretStr(KEY))
MOCO_FIXTURES = Path(__file__).parents[1] / "connectors" / "moco" / "fixtures"
MOCO_FILES = {
    "/api/v1/users": "users",
    "/api/v1/schedules": "schedules",
    "/api/v1/activities": "activities",
}
NOTION_CONFIG = {"projectsDatabaseId": "a" * 32, "clientsDatabaseId": "b" * 32}
JIRA_CONFIG = {"baseUrl": "https://acme.atlassian.net", "projects": ["SYN"]}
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
    recorder = CallRecorder(respond, allowed_posts={"/v1/search"})
    with respx.mock(assert_all_called=False) as router:
        recorder.install(router)
        yield recorder


@pytest.mark.req("REQ-007")
@pytest.mark.req("REQ-008")
@pytest.mark.parametrize(
    ("source", "config"),
    [("moco", MOCO_CONFIG), ("jira", JIRA_CONFIG), ("notion", NOTION_CONFIG)],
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
@pytest.mark.parametrize(("source", "config"), [("moco", MOCO_CONFIG), ("jira", JIRA_CONFIG)])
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
async def test_req007_teamos_run_queues_no_people_match(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    seed(owner, "notion", NOTION_CONFIG)
    await run(worker_engine, "sync.backfill", "notion")
    assert not rows(owner, JOBS)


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
    with pytest.raises(error) as raised:
        await run(worker_engine, "sync.backfill", source)
    assert "synthetic-token" not in str(raised.value)
    assert not recorder.calls


@pytest.mark.req("REQ-057")
async def test_req057_teamos_excluded_loader_without_tenant_stops_before_any_request(
    worker_engine: AsyncEngine,  # noqa: F811
    recorder: CallRecorder,
) -> None:
    with pytest.raises(MissingTenantContextError):
        await load_excluded_pages(worker_engine, "")
    assert not recorder.calls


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
async def test_req011_backfill_and_incremental_share_one_budget_per_tenant_and_source(
    owner: Engine,
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    seed(owner, "moco", MOCO_CONFIG)
    open_connector = make_open_connector(worker_engine, SETTINGS)
    budgets = []
    for _ in range(2):
        async with open_connector(TENANT, "moco") as connector:
            budgets.append(connector._client._budget)  # type: ignore[attr-defined]  # noqa: SLF001
    assert budgets[0] is budgets[1]


def _setup(source: str, config: dict[str, Any], **credentials: str) -> ConnectorSetup:
    base = f"https://acme.{'mocoapp.com' if source == 'moco' else 'atlassian.net'}"
    budget = RequestBudget(limit=10, window_seconds=60)
    return ConnectorSetup(source, base, credentials, budget, config)


@pytest.mark.req("REQ-070")
@pytest.mark.parametrize(
    ("source", "config", "credentials", "error"),
    [
        ("moco", {}, {"account": "a"}, CredentialError),
        ("jira", {}, {"secret": "s"}, CredentialError),
        ("jira", {"projects": "SYN"}, {"secret": "s", "account": "a"}, ValueError),
        ("jira", {"sprintField": 1}, {"secret": "s", "account": "a"}, ValueError),
        ("notion", {"projectsDatabaseId": "a" * 32}, {"secret": "s"}, ValueError),
    ],
)
async def test_req070_a_factory_rejects_a_bad_setup_before_any_client_exists(
    source: str, config: dict[str, Any], credentials: dict[str, str], error: type[Exception]
) -> None:
    with pytest.raises(error):
        async with FACTORIES[source](_setup(source, config, **credentials)):
            pass


@pytest.mark.req("REQ-070")
async def test_req070_without_a_configured_key_the_job_fails_before_reading_anything(
    worker_engine: AsyncEngine,  # noqa: F811
) -> None:
    open_connector = make_open_connector(worker_engine, Settings(aiad_env="dev"))
    with pytest.raises(CredentialError):
        async with open_connector(TENANT, "moco"):
            pass
