"""Asana reconcile listing and the handling of a project that Asana no longer returns.

Fake transport, synthetic data only.
"""

import json
from typing import Any

import httpx
import pytest
import respx
import structlog

from aiad.connectors.asana.connector import MAX_LIST_PAGES, PAGE_SIZE, NoProjectLeftError
from aiad.sync.reconcile import _only_kept_projects
from connectors.asana.test_asana_sync import BASE, P1, P2, P3, FakeAsana, _collect, _ids


class GoneAsana(FakeAsana):
    """As `FakeAsana`, but `gone` projects answer with a status on every path and the projects
    in `tasks_gone` only on the task list."""

    def __init__(self, counts: dict[str, int]) -> None:
        super().__init__(counts)
        self.gone: dict[str, int] = {}
        self.tasks_gone: dict[str, int] = {}

    def respond(self, request: httpx.Request) -> httpx.Response:
        path, params = request.url.path, request.url.params
        is_tasks = path == "/api/1.0/tasks"
        gid = params["project"] if is_tasks else path.rsplit("/", 1)[-1]
        status = self.gone.get(gid) or (self.tasks_gone.get(gid) if is_tasks else None)
        if status:
            return httpx.Response(status, json={"errors": [{"message": "refused"}]})
        return super().respond(request)


@pytest.mark.req("REQ-009")
async def test_req009_reconcile_lists_the_selected_projects_and_their_tasks() -> None:
    fake = GoneAsana({P1: 3, P2: 2, P3: 4})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        listed = await fake.connector([P1, P2]).reconcile()
    assert listed["project"] == {P1, P2}
    # P3 is not selected: its tasks are not listed, so the purge removes the stored ones.
    assert listed["task"] == {f"{P1}{n:04d}" for n in range(3)} | {f"{P2}{n:04d}" for n in range(2)}
    assert all(c.method == "GET" for c in fake.calls.calls)


@pytest.mark.req("REQ-009")
async def test_req009_reconcile_lists_every_page_with_no_cap() -> None:
    total = PAGE_SIZE * (MAX_LIST_PAGES + 2) + 7  # more rows than an Admin list may show
    fake = GoneAsana({P1: total})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        listed = await fake.connector([P1]).reconcile()
    assert len(listed["task"]) == total


@pytest.mark.req("REQ-009")
async def test_req009_a_deleted_project_is_not_listed_and_does_not_fail() -> None:
    fake = GoneAsana({P1: 2, P2: 2, P3: 2})
    fake.gone = {P2: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        listed = await fake.connector([P1, P2, P3]).reconcile()
    assert listed["project"] == {P1, P3}
    assert listed["task"] == {f"{P}{n:04d}" for P in (P1, P3) for n in range(2)}


@pytest.mark.req("REQ-009")
@pytest.mark.parametrize("gone", ["gone", "tasks_gone"])
async def test_req009_a_forbidden_project_fails_the_listing_so_nothing_is_deleted(
    gone: str,
) -> None:
    # A 403 can be a pause in the access: it must not read as "deleted".
    fake = GoneAsana({P1: 2, P2: 2})
    setattr(fake, gone, {P2: 403})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        with pytest.raises(httpx.HTTPStatusError):
            await fake.connector([P1, P2]).reconcile()


@pytest.mark.req("REQ-009")
async def test_req009_a_server_error_fails_the_listing_so_nothing_is_deleted() -> None:
    fake = GoneAsana({P1: 2})
    fake.gone = {P1: 500}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        with pytest.raises(httpx.HTTPStatusError):
            await fake.connector([P1]).reconcile()


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
async def test_req009_a_sync_run_skips_a_project_that_is_gone_and_goes_on() -> None:
    fake = GoneAsana({P1: 2, P2: 2, P3: 2})
    fake.gone = {P2: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2, P3]).backfill(None))
        again = await _collect(fake.connector([P1, P2, P3]).incremental(None, None))
    for run in (pages, again):
        assert _ids(run, "project") == [P1, P3]
        assert len(_ids(run, "task")) == 4
        assert run[-1].next_cursor is None


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
async def test_req009_the_last_project_gone_still_ends_the_run() -> None:
    fake = GoneAsana({P1: 1, P2: 1})
    fake.gone = {P2: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(None))
    assert _ids(pages, "project") == [P1]
    assert pages[-1].next_cursor is None


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
@pytest.mark.parametrize("gone", ["gone", "tasks_gone"])
async def test_req009_a_forbidden_project_fails_the_sync_run(gone: str) -> None:
    fake = GoneAsana({P1: 1, P2: 1})
    setattr(fake, gone, {P2: 403})
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        with pytest.raises(httpx.HTTPStatusError) as raised:
            await _collect(fake.connector([P1, P2]).backfill(None))
    assert raised.value.response.status_code == 403


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
async def test_req009_a_run_fails_when_every_selected_project_is_gone() -> None:
    fake = GoneAsana({P1: 1, P2: 1})
    fake.gone = {P1: 404, P2: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages: list[object] = []
        with pytest.raises(NoProjectLeftError):
            async for page in fake.connector([P1, P2]).backfill(None):
                pages.append(page)
    # No page, so no cursor moves: the next run starts at the first project and fails again.
    assert pages == []


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
async def test_req009_a_resumed_run_with_only_gone_projects_left_ends_normally() -> None:
    # P1 was read before the resume, so the source still has a project.
    fake = GoneAsana({P1: 1, P2: 1, P3: 1})
    fake.gone = {P2: 404, P3: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2, P3]).backfill(f"{P2}:"))
    assert _ids(pages, "project") == []
    assert pages[-1].next_cursor is None


@pytest.mark.req("REQ-009")
async def test_req009_a_run_logs_the_count_of_skipped_projects_and_no_id() -> None:
    fake = GoneAsana({P1: 1, P2: 1, P3: 1})
    fake.gone = {P2: 404}
    with respx.mock(base_url=BASE) as router, structlog.testing.capture_logs() as logs:
        fake.calls.install(router)
        await _collect(fake.connector([P1, P2, P3]).backfill(None))
    assert logs == [{"event": "asana_projects_skipped", "log_level": "warning", "count": 1}]


@pytest.mark.req("REQ-009")
@pytest.mark.req("REQ-007")
async def test_req009_a_project_that_goes_after_its_record_was_read_keeps_the_run_alive() -> None:
    fake = GoneAsana({P1: 1, P2: 1})
    fake.tasks_gone = {P1: 404}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(None))
    assert _ids(pages, "project") == [P1, P2]
    assert _ids(pages, "task") == [f"{P2}0000"]
    assert pages[-1].next_cursor is None


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    ("payload", "kept", "expected"),
    [
        # The project that left goes with its section name; the order of the others stays.
        (
            {"project_gids": ["1", "2", "3"], "section_names": ["A", "B", "C"], "completed": False},
            {"1", "3"},
            {"project_gids": ["1", "3"], "section_names": ["A", "C"], "completed": False},
        ),
        ({"project_gids": ["1", "2"], "section_names": ["", "B"]}, {"2"}, ["2", "B"]),
        # A short section list does not fail the change.
        ({"project_gids": ["1", "2"], "section_names": ["A"]}, {"2"}, ["2", ""]),
        ({"project_gids": ["1", "2"]}, {"1"}, {"project_gids": ["1"]}),
        # Nothing changes: no new payload.
        ({"project_gids": ["1", "2"], "section_names": ["A", "B"]}, {"1", "2", "9"}, None),
        # No project stays: the task belongs to the guarded delete.
        ({"project_gids": ["1", "2"], "section_names": ["A", "B"]}, {"9"}, None),
        ({"project_gids": [], "section_names": []}, {"1"}, None),
        ({"project_gids": None}, {"1"}, None),
        ({}, {"1"}, None),
    ],
)
def test_req098_a_task_payload_keeps_only_the_projects_that_stay(
    payload: dict[str, Any], kept: set[str], expected: Any
) -> None:
    if isinstance(expected, list):
        expected = {"project_gids": [expected[0]], "section_names": [expected[1]]}
    before = json.dumps(payload)
    assert _only_kept_projects(payload, frozenset(kept)) == expected
    assert json.dumps(payload) == before  # the stored payload object is not changed in place
