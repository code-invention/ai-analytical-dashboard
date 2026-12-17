"""Asana backfill and incremental sync on a fake Asana transport (synthetic data only)."""

# ruff: noqa: F811

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime

import httpx
import pytest
import respx
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.connectors.asana import mapping
from aiad.connectors.asana.connector import AsanaConnector
from aiad.sync.backfill import run_backfill
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import SyncPage
from aiad.sync.http import SourceClient
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import TENANT, opened, source, worker_engine  # noqa: F401
from sync.recorder import CallRecorder

BASE = "https://app.asana.com"
P1, P2, P3 = "1001", "1002", "1003"
NOW = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)
PAGE = 100


class FakeAsana:
    """Projects with tasks; `/tasks` pages by an offset token `t<start>`."""

    def __init__(self, counts: dict[str, int]) -> None:
        self.counts = counts
        self.projects = {
            gid: {"gid": gid, "name": f"SYN-P-{gid}", "archived": False} for gid in counts
        }
        self.refused: set[str] = set()
        self.extra: dict[str, list[dict[str, object]]] = {}
        self.calls = CallRecorder(self.respond)

    def task(self, gid: str, n: int) -> dict[str, object]:
        return {
            "gid": f"{gid}{n:04d}",
            "completed": False,
            "memberships": [{"project": {"gid": gid}, "section": {"name": f"S{n % 2}"}}],
        }

    def respond(self, request: httpx.Request) -> httpx.Response:
        path, params = request.url.path, request.url.params
        if path.startswith("/api/1.0/projects/"):
            return httpx.Response(200, json={"data": self.projects[path.rsplit("/", 1)[1]]})
        assert path == "/api/1.0/tasks", path
        gid = params["project"]
        token = params.get("offset", "")
        if token in self.refused:
            self.refused.discard(token)
            return httpx.Response(400, json={"errors": [{"message": "offset expired"}]})
        start = int(token[1:]) if token else 0
        every = [self.task(gid, n) for n in range(self.counts[gid])] + self.extra.get(gid, [])
        chunk = every[start : start + PAGE]
        nxt = {"offset": f"t{start + PAGE}"} if start + PAGE < len(every) else None
        return httpx.Response(200, json={"data": chunk, "next_page": nxt})

    def connector(
        self, projects: list[str], clock: Callable[[], datetime] = lambda: NOW
    ) -> AsanaConnector:
        return AsanaConnector(
            SourceClient("asana", BASE, RequestBudget(limit=10000, window_seconds=60)),
            projects=projects,
            clock=clock,
        )

    def paths(self) -> list[str]:
        return [c.url.path for c in self.calls.calls]


async def _collect(pages: AsyncIterator[SyncPage]) -> list[SyncPage]:
    return [page async for page in pages]


def _ids(pages: list[SyncPage], entity: str) -> list[str]:
    return [r.source_id for p in pages for r in p.records if r.entity == entity]


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-007")
async def test_req098_backfill_pages_two_projects_and_asks_for_the_24_month_window() -> None:
    fake = FakeAsana({P1: 250, P2: 120})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(None))
    assert _ids(pages, "project") == [P1, P2]
    assert len(_ids(pages, "task")) == 370
    assert [p.next_cursor for p in pages] == [
        f"{P1}:t100",
        f"{P1}:t200",
        f"{P2}:",
        f"{P2}:t100",
        None,
    ]
    tasks = [c for c in fake.calls.calls if c.url.path == "/api/1.0/tasks"]
    assert {c.url.params["completed_since"] for c in tasks} == {"2024-12-17T10:00:00Z"}
    assert {c.url.params["limit"] for c in tasks} == {"100"}
    assert all("modified_since" not in c.url.params for c in tasks)
    assert all(c.method == "GET" and "opt_fields" in c.url.params for c in fake.calls.calls)


@pytest.mark.req("REQ-007")
async def test_req007_a_resume_continues_at_the_stored_offset_without_a_project_request() -> None:
    fake = FakeAsana({P1: 250, P2: 5})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(f"{P1}:t100"))
    assert fake.paths()[0] == "/api/1.0/tasks"
    assert _ids(pages, "project") == [P2]
    assert len(_ids(pages, "task")) == 150 + 5
    assert fake.calls.calls[0].url.params["offset"] == "t100"


@pytest.mark.req("REQ-007")
async def test_req007_a_refused_offset_token_reads_the_project_again_from_page_one() -> None:
    fake = FakeAsana({P1: 150})
    fake.refused = {"t100"}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1]).backfill(f"{P1}:t100"))
    assert len(_ids(pages, "task")) == 150
    assert pages[-1].next_cursor is None
    offsets = [c.url.params.get("offset") for c in fake.calls.calls]
    assert offsets == ["t100", None, "t100"]


@pytest.mark.req("REQ-007")
async def test_req007_a_refusal_without_a_stored_token_is_an_error() -> None:
    fake = FakeAsana({P1: 5})
    fake.refused = {""}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        with pytest.raises(httpx.HTTPStatusError):
            await _collect(fake.connector([P1]).backfill(None))


@pytest.mark.req("REQ-098")
async def test_req098_a_task_in_two_selected_projects_lists_both_and_hides_the_third() -> None:
    fake = FakeAsana({P1: 0, P2: 0})
    shared: dict[str, object] = {
        "gid": "9001",
        "memberships": [
            {"project": {"gid": P1}, "section": {"name": "Doing"}},
            {"project": {"gid": P2}, "section": {"name": "Review"}},
            {"project": {"gid": P3}, "section": {"name": "Hidden"}},
        ],
    }
    fake.extra = {P1: [shared], P2: [shared]}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(None))
    records = [r for p in pages for r in p.records if r.entity == "task"]
    assert {r.source_id for r in records} == {"9001"}
    for record in records:
        assert record.payload["project_gids"] == [P1, P2]
        assert record.payload["section_names"] == ["Doing", "Review"]
        assert P3 not in repr(record.payload) and "Hidden" not in repr(record.payload)


@pytest.mark.req("REQ-098")
async def test_req098_no_request_names_a_project_the_config_does_not_list() -> None:
    fake = FakeAsana({P1: 3, P2: 3})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        await _collect(fake.connector([P1]).backfill(None))
        await _collect(fake.connector([P1]).incremental(None, None))
    for call in fake.calls.calls:
        assert P2 not in call.url.path and call.url.params.get("project", P1) == P1


@pytest.mark.req("REQ-098")
async def test_req098_no_selected_project_means_no_request() -> None:
    fake = FakeAsana({P1: 3})
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([]).backfill(None))
    assert pages == [SyncPage([], None)]
    assert fake.calls.calls == []


@pytest.mark.req("REQ-008")
@pytest.mark.req("REQ-098")
async def test_req008_incremental_reads_each_project_once_then_its_changed_tasks() -> None:
    fake = FakeAsana({P1: 2, P2: 1})
    fake.projects[P1] = {"gid": P1, "name": "SYN-RENAMED", "archived": True}
    since = datetime(2026, 12, 17, 8, 30, tzinfo=UTC)
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).incremental(None, since))
    assert fake.paths() == [
        f"/api/1.0/projects/{P1}", "/api/1.0/tasks", f"/api/1.0/projects/{P2}", "/api/1.0/tasks",
    ]  # fmt: skip
    project = next(r for p in pages for r in p.records if r.source_id == P1)
    assert (project.payload["name"], project.payload["archived"]) == ("SYN-RENAMED", True)
    tasks = [c for c in fake.calls.calls if c.url.path == "/api/1.0/tasks"]
    assert {c.url.params["modified_since"] for c in tasks} == {"2026-12-17T08:30:00Z"}
    assert all("completed_since" not in c.url.params for c in tasks)
    assert len(_ids(pages, "task")) == 3


@pytest.mark.req("REQ-008")
async def test_req008_incremental_without_since_reads_the_default_window() -> None:
    fake = FakeAsana({P1: 1})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        await _collect(fake.connector([P1]).incremental(None, None))
    assert fake.calls.calls[1].url.params["modified_since"] == "2026-12-17T08:00:00Z"
    with pytest.raises(ValueError, match="timezone"):
        fake.connector([P1]).incremental(None, datetime(2026, 12, 17, 8, 0))


@pytest.mark.req("REQ-008")
async def test_req008_a_changed_task_carries_its_new_values() -> None:
    fake = FakeAsana({P1: 0})
    done = {**fake.task(P1, 1), "completed": True, "completed_at": "2026-12-17T09:00:00.000Z"}
    fake.extra = {P1: [done]}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1]).incremental(None, NOW))
    task = next(r for p in pages for r in p.records if r.entity == "task")
    assert task.payload["completed"] is True
    assert task.payload["completed_at"] == "2026-12-17T09:00:00.000Z"
    assert set(task.payload) == mapping.TASK_FIELDS


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize("cursor", ["nonsense", "abc:t1", ":t1"])
async def test_req007_a_malformed_cursor_fails_fast(cursor: str) -> None:
    fake = FakeAsana({P1: 1})
    with pytest.raises(ValueError, match="cursor"):
        await _collect(fake.connector([P1]).backfill(cursor))


@pytest.mark.req("REQ-007")
async def test_req007_a_cursor_of_a_project_no_longer_selected_starts_again() -> None:
    fake = FakeAsana({P1: 2})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1]).backfill(f"{P3}:t100"))
    assert _ids(pages, "project") == [P1]


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 12, 17, 10, 0, tzinfo=UTC), "2024-12-17T10:00:00Z"),
        (datetime(2028, 2, 29, 0, 0, tzinfo=UTC), "2026-02-28T00:00:00Z"),
    ],
)
async def test_req007_the_window_is_24_calendar_months(now: datetime, expected: str) -> None:
    fake = FakeAsana({P1: 1})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        await _collect(fake.connector([P1], lambda: now).backfill(None))
    assert fake.calls.calls[1].url.params["completed_since"] == expected


@pytest.mark.req("REQ-011")
async def test_req011_a_429_waits_retry_after_and_the_run_continues() -> None:
    fake = FakeAsana({P1: 2})
    sent = {"n": 0}

    def respond(request: httpx.Request) -> httpx.Response:
        sent["n"] += 1
        if sent["n"] == 2:
            return httpx.Response(429, headers={"retry-after": "0"})
        return fake.respond(request)

    recorder = CallRecorder(respond)
    with respx.mock(base_url=BASE) as router:
        recorder.install(router)
        pages = await _collect(fake.connector([P1]).backfill(None))
    assert len(_ids(pages, "task")) == 2
    assert [c.url.path for c in recorder.calls][1:3] == ["/api/1.0/tasks"] * 2


async def _rows(url: str, name: str) -> list[str]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT entity || ':' || source_id FROM raw.record WHERE source = :s ORDER BY 1"),
            {"s": name},
        )
        found = [str(r[0]) for r in rows]
    engine.dispose()
    return found


@pytest.mark.integration
@pytest.mark.req("REQ-007")
async def test_req007_a_killed_backfill_resumes_from_its_cursor_with_one_record_per_task(
    worker_engine: AsyncEngine,
    migrated_url: str,
    source: str,
) -> None:
    fake = FakeAsana({P1: 250, P2: 120})
    calls = {"tasks": 0}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/1.0/tasks":
            calls["tasks"] += 1
            if calls["tasks"] == 3:
                raise httpx.ConnectError("killed")
        return fake.respond(request)

    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO app.connector (tenant_id, source) VALUES (:t, :s)"),
            {"t": TENANT, "s": source},
        )
    engine.dispose()
    try:
        with respx.mock(base_url=BASE) as router:
            CallRecorder(respond).install(router)
            with pytest.raises(httpx.ConnectError):
                await run_backfill(worker_engine, TENANT, source, opened(fake.connector([P1, P2])))
            first = len(await _rows(migrated_url, "asana"))
            await run_backfill(worker_engine, TENANT, source, opened(fake.connector([P1, P2])))
        rows = await _rows(migrated_url, "asana")
        assert first > 0
        assert len(rows) == len(set(rows)) == 2 + 370
    finally:
        engine = create_engine(migrated_url)
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM raw.record WHERE source = 'asana'"))
        engine.dispose()
