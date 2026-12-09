"""TeamOS project text sections from the page body (AIAD-398, REQ-005, REQ-057, REQ-077)."""

import json
from typing import Any

import httpx
import pytest
import respx
import structlog.testing

from aiad.connectors.teamos import mapping
from aiad.connectors.teamos.connector import POST_ALLOWLIST, TeamOsConnector
from aiad.safe_text import MAX_SECTION_LENGTH
from aiad.sync.budget import RequestBudget
from aiad.sync.http import SourceClient
from connectors.teamos.test_teamos import (
    BASE,
    HR,
    PROJECT_PROPS,
    PROJECTS_DB,
    collect,
    in_db,
    page,
    router,  # noqa: F401, F811
    uid,
)


def _heading(text: str, kind: str = "heading_2") -> dict[str, Any]:
    return {"type": kind, kind: {"rich_text": [{"plain_text": text}]}}


def _para(text: str, kind: str = "paragraph") -> dict[str, Any]:
    return {"type": kind, kind: {"rich_text": [{"plain_text": text}]}}


def _build(
    router: respx.MockRouter,  # noqa: F811
    pages: list[dict[str, Any]],
    blocks: list[dict[str, Any]],
) -> tuple[TeamOsConnector, list[str]]:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/search":
            return httpx.Response(200, json={"results": pages, "has_more": False})
        if path.endswith("/children"):
            calls.append(path)
            return httpx.Response(200, json={"results": blocks, "has_more": False})
        if path.startswith("/v1/databases/"):
            return httpx.Response(200, json={"parent": {"type": "workspace", "workspace": True}})
        return httpx.Response(404)

    router.route().mock(side_effect=respond)
    client = SourceClient(
        "notion",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )

    async def load() -> list[str]:
        return [HR]

    return TeamOsConnector(client, load, projects_database_id=PROJECTS_DB), calls


def _project(records: list[Any]) -> dict[str, Any]:
    return next(dict(r.payload) for r in records if r.entity == "project")


@pytest.mark.req("REQ-005")
async def test_req005_sections_are_cut_at_2000_and_lists_are_lines(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    long_text = " ".join(["alpha"] * 500)  # 2,999 characters
    blocks = [
        _heading("Project Overview"),
        _para(long_text),
        _heading("Success Criteria", "heading_3"),
        _para("first", "bulleted_list_item"),
        _para("second", "numbered_list_item"),
        _para("third", "to_do"),
        _heading("Business Value / Why This Project Exists", "heading_1"),
        _para("One reason."),
        _heading("Team"),
        _para("ignored"),
    ]
    conn, _ = _build(router, [page(1, in_db(PROJECTS_DB), PROJECT_PROPS)], blocks)
    fields = _project(await collect(conn))
    assert len(fields["overview"]) <= MAX_SECTION_LENGTH and fields["overview"].endswith("…")
    assert fields["success_criteria"] == "- first\n- second\n- third"
    assert fields["business_value"] == "One reason."
    assert "ignored" not in json.dumps(fields)


@pytest.mark.req("REQ-030")
async def test_req030_a_page_without_the_sections_gives_null(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    conn, _ = _build(router, [page(1, in_db(PROJECTS_DB), PROJECT_PROPS)], [_para("loose text")])
    fields = _project(await collect(conn))
    assert [fields[f] for f in mapping.SECTION_FIELDS] == [None, None, None]


@pytest.mark.req("REQ-057")
async def test_req057_an_excluded_page_has_no_block_read(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    excluded = page(2, in_db(PROJECTS_DB), PROJECT_PROPS)
    excluded["id"] = HR
    conn, calls = _build(router, [excluded], [_heading("Project Overview"), _para("secret text")])
    assert await collect(conn) == [] and calls == []


@pytest.mark.req("REQ-077")
def test_req077_sections_are_cleaned_and_a_mention_is_redacted() -> None:
    mention = {"plain_text": "Jane Doe", "mention": {"type": "user"}}
    blocks = [
        _heading("project overview"),
        {"type": "paragraph", "paragraph": {"rich_text": [mention, {"plain_text": " a\x00b"}]}},
        _heading("Success Criteria"),
        _para("   "),
        _heading("Business Value"),
    ]
    out = mapping.page_sections(blocks)
    assert out == {"overview": "[mention] ab", "success_criteria": None, "business_value": None}


@pytest.mark.req("REQ-005")
def test_req005_a_multi_line_list_item_indents_its_continuation_lines() -> None:
    nl = chr(10)
    blocks = [
        _heading("Success Criteria"),
        {
            "type": "bulleted_list_item",
            "bulleted_list_item": {"rich_text": [{"plain_text": "a" + nl + "b"}]},
        },
        _para("c" + nl + "d"),
    ]
    assert (
        mapping.page_sections(blocks)["success_criteria"]
        == "- a" + nl + "  b" + nl + "c" + nl + "d"
    )


@pytest.mark.req("REQ-005")
def test_req005_map_project_cleans_sections_again() -> None:
    fields = mapping.map_project(
        page(1, in_db(PROJECTS_DB)),
        [],
        sections={"overview": "x\x00y", "success_criteria": "z" * 3000},
    )
    assert fields["overview"] == "xy" and len(fields["success_criteria"]) == MAX_SECTION_LENGTH
    assert fields["business_value"] is None


def _status_router(
    router: respx.MockRouter,  # noqa: F811
    status: int,
    project_count: int = 2,
) -> tuple[TeamOsConnector, list[str]]:
    pages = [page(n, in_db(PROJECTS_DB), PROJECT_PROPS) for n in range(1, project_count + 1)]
    seen: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/search":
            return httpx.Response(200, json={"results": pages, "has_more": False})
        if path.endswith("/children"):
            seen.append(path)
            if uid(1).replace("-", "") in path.replace("-", "") and status != 200:
                return httpx.Response(status, json={"message": "x"})
            blocks = [_heading("Project Overview"), _para("text")]
            return httpx.Response(200, json={"results": blocks, "has_more": False})
        if path.startswith("/v1/databases/"):
            return httpx.Response(200, json={"parent": {"type": "workspace", "workspace": True}})
        return httpx.Response(404)

    router.route().mock(side_effect=respond)
    client = SourceClient(
        "notion",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )

    async def load() -> list[str]:
        return [HR]

    return TeamOsConnector(client, load, projects_database_id=PROJECTS_DB), seen


@pytest.mark.req("REQ-057")
async def test_req057_reconcile_makes_no_block_read_and_returns_the_same_ids(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    conn, seen = _status_router(router, 200)
    ids = await conn.reconcile()
    assert seen == []
    full = {r.source_id for r in await collect(conn) if r.entity == "project"}
    assert ids["project"] == full and len(seen) == 2


@pytest.mark.req("REQ-057")
async def test_req057_reconcile_survives_a_page_whose_blocks_fail(
    router: respx.MockRouter,  # noqa: F811
) -> None:
    conn, seen = _status_router(router, 500)
    assert len((await conn.reconcile())["project"]) == 2 and seen == []


@pytest.mark.req("REQ-005")
@pytest.mark.parametrize("status", [403, 404])
async def test_req005_a_denied_block_read_stores_null_sections_and_the_run_goes_on(
    router: respx.MockRouter,  # noqa: F811
    status: int,
) -> None:
    conn, _ = _status_router(router, status)
    with structlog.testing.capture_logs() as logs:
        projects = [r for r in await collect(conn) if r.entity == "project"]
    first, second = (dict(r.payload) for r in projects)
    assert [first[f] for f in mapping.SECTION_FIELDS] == [None, None, None]
    assert second["overview"] == "text"
    warnings = [log for log in logs if log["event"] == "teamos_block_read_denied"]
    assert len(warnings) == 1 and set(warnings[0]) == {"event", "log_level", "page_id"}


@pytest.mark.req("REQ-005")
@pytest.mark.parametrize("status", [401, 500])
async def test_req005_a_401_or_server_error_on_a_block_read_fails_the_run(
    router: respx.MockRouter,  # noqa: F811
    status: int,
) -> None:
    conn, _ = _status_router(router, status)
    with pytest.raises(httpx.HTTPStatusError):
        await collect(conn)
