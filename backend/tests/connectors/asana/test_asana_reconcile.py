"""Asana reconcile listing and the handling of a project that Asana no longer returns.

Fake transport, synthetic data only.
"""

import httpx
import pytest
import respx

from aiad.connectors.asana.connector import MAX_LIST_PAGES, PAGE_SIZE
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
async def test_req009_a_deleted_or_forbidden_project_is_not_listed_and_does_not_fail() -> None:
    fake = GoneAsana({P1: 2, P2: 2, P3: 2})
    fake.gone = {P2: 404, P3: 403}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        listed = await fake.connector([P1, P2, P3]).reconcile()
    assert listed["project"] == {P1}
    assert listed["task"] == {f"{P1}0000", f"{P1}0001"}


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
    fake.gone = {P2: 403}
    with respx.mock(base_url=BASE) as router:
        fake.calls.install(router)
        pages = await _collect(fake.connector([P1, P2]).backfill(None))
    assert _ids(pages, "project") == [P1]
    assert pages[-1].next_cursor is None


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
