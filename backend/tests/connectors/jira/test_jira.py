"""Jira connector tests on synthetic payloads; the recorder fails on any write call."""

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from aiad.connectors.jira.connector import JiraConnector, selected_projects
from aiad.connectors.jira.mapping import ALLOWLISTS
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector, RawRecord
from aiad.sync.http import SourceClient
from aiad.sync.raw_writer import filter_payload
from sync.recorder import CallRecorder

BASE = "https://synthetic.atlassian.net"
USER = {
    "accountId": "acc-001",
    "displayName": "Synthetic Person",
    "emailAddress": "s@example.test",
}
ISO = "2026-01-05T09:00:00.000+0000"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)

Data = dict[str, list[dict[str, Any]]]


def issue(n: int, project: str) -> dict[str, Any]:
    return {
        "id": str(1000 + n),
        "key": f"{project}-{n}",
        "fields": {
            "project": {"key": project},
            "issuetype": {"name": "Story"},
            "status": {"name": "Done"},
            "priority": {"name": "High"},
            "assignee": USER,
            "created": "2026-01-02T09:00:00.000+0000",
            "updated": ISO,
            "resolutiondate": ISO,
            "customfield_10020": [{"id": 7, "state": "closed"}, {"id": 8, "state": "active"}],
            "parent": {"key": f"{project}-1", "fields": {"issuetype": {"name": "Epic"}}},
            "worklog": {"worklogs": [{"timeSpent": "1h", "comment": "secret text"}]},
            "comment": {"comments": [{"body": "never stored"}]},
            "attachment": [{"filename": "x.png"}],
            "issuelinks": [{"outwardIssue": {"key": "OTH-9"}}],
        },
        "changelog": {
            "histories": [
                {
                    "id": "h1",
                    "created": "2026-01-03T09:00:00.000+0000",
                    "author": USER,
                    "items": [
                        {"field": "status", "fromString": "Open", "toString": "Done"},
                        {"field": "description", "fromString": "old text", "toString": "new"},
                    ],
                }
            ]
        },
    }


def make_responder(data: Data, pages: int = 1) -> Callable[[httpx.Request], httpx.Response]:
    def respond(request: httpx.Request) -> httpx.Response:
        path, params = request.url.path, dict(request.url.params)
        if path == "/rest/api/3/myself":
            return httpx.Response(200, json=USER)
        if path == "/rest/api/3/search/jql":
            issues = [i for p, rows in data.items() if p in params["jql"] for i in rows]
            if params.get("expand") != "changelog":
                issues = [{k: v for k, v in i.items() if k != "changelog"} for i in issues]
            if pages > 1 and "nextPageToken" not in params:
                return httpx.Response(200, json={"issues": issues[:1], "nextPageToken": "t2"})
            return httpx.Response(200, json={"issues": issues[1:] if pages > 1 else issues})
        if path == "/rest/agile/1.0/board":
            key = params["projectKeyOrId"]
            board = {"id": 3, "location": {"projectKey": key}}
            return httpx.Response(200, json={"isLast": True, "values": [board]})
        if path.endswith("/sprint"):
            sprint = {
                "id": 8,
                "name": "Sprint 8",
                "state": "active",
                "originBoardId": 3,
                "startDate": "2026-01-01",
                "goal": "free text",
            }
            return httpx.Response(200, json={"isLast": True, "values": [sprint]})
        if path.endswith("/changelog"):
            return httpx.Response(200, json={"total": 0, "isLast": True, "values": []})
        if "/comment" in path:
            comment = {"body": "live", "created": ISO, "author": USER}
            return httpx.Response(200, json={"comments": [comment]})
        if path.startswith("/rest/api/3/issue/") and "fields" in params:
            key = path.rsplit("/", 1)[1]
            moved = {"ABC-77": "TAL", "ABC-78": "OTH"}
            project = moved.get(key, key.rpartition("-")[0])
            return httpx.Response(200, json={"fields": {"project": {"key": project}}})
        return httpx.Response(404)

    return respond


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


def build(
    router: respx.MockRouter,
    projects: list[str],
    data: Data,
    pages: int = 1,
    now: datetime = NOW,
) -> tuple[JiraConnector, CallRecorder]:
    recorder = CallRecorder(make_responder(data, pages))
    recorder.install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=10_000, window_seconds=60))
    return JiraConnector(client, projects, clock=lambda: now), recorder


async def collect(conn: JiraConnector, mode: str = "backfill") -> list[RawRecord]:
    args = (None, None) if mode == "incremental" else (None,)
    return [record async for page in getattr(conn, mode)(*args) for record in page.records]


def stored(records: list[RawRecord]) -> list[dict[str, Any]]:
    """What write_raw keeps: the payload after the allowlist filter."""
    return [filter_payload(ALLOWLISTS[r.entity], dict(r.payload)) for r in records]


@pytest.mark.req("REQ-004")
async def test_req004_tal_selected_stores_no_tal_data(router: respx.MockRouter) -> None:
    data = {"ABC": [issue(2, "ABC")], "TAL": [issue(3, "TAL")]}
    conn, recorder = build(router, ["TAL", "ABC"], data)
    records = await collect(conn)
    assert records
    assert all("TAL" not in json.dumps(r.payload) for r in records)
    assert not any("TAL" in str(c.url) for c in recorder.calls)


@pytest.mark.req("REQ-004")
async def test_req004_only_tal_selected_makes_no_request(router: respx.MockRouter) -> None:
    conn, recorder = build(router, ["tal"], {"TAL": [issue(3, "TAL")]})
    assert await collect(conn) == []
    assert recorder.calls == []


@pytest.mark.req("REQ-004")
async def test_req004_tal_issue_in_response_is_dropped(router: respx.MockRouter) -> None:
    conn, _ = build(router, ["ABC"], {"ABC": [issue(2, "ABC"), issue(3, "TAL")]})
    keys = [r.payload["key"] for r in await collect(conn) if r.entity == "issue"]
    assert keys == ["ABC-2"]


@pytest.mark.req("REQ-004")
async def test_req004_worklogs_comments_attachments_links_are_not_stored(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router, ["ABC"], {"ABC": [issue(2, "ABC")]})
    dumped = json.dumps(stored(await collect(conn)))
    banned = ("secret text", "never stored", "x.png", "OTH-9", "old text", "Synthetic Person")
    for text in (*banned, "example.test", "free text"):
        assert text not in dumped


@pytest.mark.req("REQ-004")
async def test_req004_issue_sprint_and_status_change_fields(router: respx.MockRouter) -> None:
    conn, _ = build(router, ["ABC"], {"ABC": [issue(2, "ABC")]})
    by_entity = {r.entity: r for r in await collect(conn)}
    assert by_entity["issue"].source_id == "1002"
    assert stored([by_entity["issue"]])[0] == {
        "key": "ABC-2",
        "project": "ABC",
        "type": "Story",
        "status": "Done",
        "priority": "High",
        "assignee_id": "acc-001",
        "created": "2026-01-02T09:00:00.000+0000",
        "updated": ISO,
        "resolved": ISO,
        "sprint_id": "8",
        "epic_key": "ABC-1",
    }
    assert stored([by_entity["sprint"]])[0]["name"] == "Sprint 8"
    change = stored([by_entity["issue_status_change"]])[0]
    assert (change["from"], change["to"], change["author_id"]) == ("Open", "Done", "acc-001")
    assert by_entity["issue_status_change"].source_id == "1002-h1"


@pytest.mark.req("REQ-010")
async def test_req010_only_selected_projects_are_stored(router: respx.MockRouter) -> None:
    data = {"AAA": [issue(2, "AAA")], "BBB": [issue(3, "BBB")], "CCC": [issue(4, "CCC")]}
    conn, recorder = build(router, ["AAA", "BBB"], data)
    keys = {r.payload["key"] for r in await collect(conn) if r.entity == "issue"}
    assert keys == {"AAA-2", "BBB-3"}
    jql = [c.url.params["jql"] for c in recorder.calls if c.url.path.endswith("search/jql")]
    assert jql
    assert all('project in ("AAA", "BBB")' in q and "CCC" not in q for q in jql)


@pytest.mark.req("REQ-010")
def test_req010_selection_rejects_bad_keys_and_drops_tal() -> None:
    assert selected_projects(["abc", "ABC", " Tal ", "DEF"]) == ["ABC", "DEF"]
    with pytest.raises(ValueError):
        selected_projects(["ABC) OR project = TAL --"])


@pytest.mark.req("REQ-004")
async def test_req004_paging_and_resume_cursor(router: respx.MockRouter) -> None:
    data = {"ABC": [issue(2, "ABC"), issue(3, "ABC")]}
    conn, recorder = build(router, ["ABC"], data, pages=2)
    pages = [p async for p in conn.backfill(None)]
    assert [p.next_cursor for p in pages] == ["issues:", "issues:t2", None]
    sprint_calls = sum("agile" in c.url.path for c in recorder.calls)
    resumed = [r async for p in conn.backfill("issues:t2") for r in p.records]
    assert [r.entity for r in resumed if r.entity == "issue"] == ["issue"]
    assert sum("agile" in c.url.path for c in recorder.calls) == sprint_calls


@pytest.mark.req("REQ-004")
async def test_req004_incremental_filters_by_updated(router: respx.MockRouter) -> None:
    conn, recorder = build(router, ["ABC"], {"ABC": [issue(2, "ABC")]})
    await collect(conn, "incremental")
    assert any("updated >= -120m" in c.url.params.get("jql", "") for c in recorder.calls)


@pytest.mark.req("REQ-004")
async def test_req004_reconcile_and_contract(router: respx.MockRouter) -> None:
    conn, _ = build(router, ["ABC"], {"ABC": [issue(2, "ABC")]})
    assert isinstance(conn, Connector)
    assert await conn.reconcile() == {
        "issue": frozenset({"1002"}),
        "sprint": frozenset({"8"}),
        "issue_status_change": frozenset({"1002-h1"}),
    }
    assert await conn.test_connection() is True


@pytest.mark.req("REQ-004")
async def test_req004_live_lookup_comments_only_for_selected_projects(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router, ["ABC", "TAL"], {})
    assert (await conn.live_lookup("comments", "ABC-2"))["comments"][0]["body"] == "live"
    calls = len(recorder.calls)
    refused = (
        ("comments", "TAL-1"),
        ("comments", "ZZZ-1"),
        ("worklog", "ABC-2"),
        ("comments", "../x"),
    )
    for kind, ref in refused:
        assert await conn.live_lookup(kind, ref) == {}
    assert len(recorder.calls) == calls


@pytest.mark.req("REQ-004")
async def test_req004_board_without_sprints_is_skipped(router: respx.MockRouter) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/sprint"):
            return httpx.Response(400, json={})
        if request.url.path.endswith("/board"):
            return httpx.Response(200, json={"isLast": True, "values": [{"id": 1}]})
        return httpx.Response(200, json={"issues": []})

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    assert await collect(JiraConnector(client, ["ABC"])) == []


@pytest.mark.req("REQ-004")
async def test_req004_epic_in_tal_is_not_stored_for_other_project(
    router: respx.MockRouter,
) -> None:
    raw = issue(2, "ABC")
    raw["fields"]["parent"] = {"key": "TAL-7", "fields": {"issuetype": {"name": "Epic"}}}
    conn, _ = build(router, ["ABC"], {"ABC": [raw]})
    records = await collect(conn)
    assert records
    assert all("TAL" not in json.dumps(r.payload) for r in records)
    assert [r.payload["epic_key"] for r in records if r.entity == "issue"] == [None]


def board_400_responder(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/board"):
        return httpx.Response(400, json={})
    return httpx.Response(200, json={"issues": []})


@pytest.mark.req("REQ-010")
async def test_req010_board_400_raises_in_sync_and_reconcile(router: respx.MockRouter) -> None:
    CallRecorder(board_400_responder).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    conn = JiraConnector(client, ["ABC"])
    with pytest.raises(httpx.HTTPStatusError):
        await collect(conn)
    with pytest.raises(httpx.HTTPStatusError):
        await conn.reconcile()


@pytest.mark.req("REQ-010")
async def test_req010_reconcile_with_no_selection_sends_nothing(router: respx.MockRouter) -> None:
    conn, recorder = build(router, ["TAL"], {"TAL": [issue(3, "TAL")]})
    assert await conn.reconcile() == {
        "issue": frozenset(),
        "sprint": frozenset(),
        "issue_status_change": frozenset(),
    }
    assert recorder.calls == []


@pytest.mark.req("REQ-077")
async def test_req077_truncated_changelog_is_paged_and_merged(router: respx.MockRouter) -> None:
    def hist(n: int) -> dict[str, Any]:
        item = {"field": "status", "fromString": f"S{n}", "toString": f"S{n + 1}"}
        return {"id": f"h{n}", "created": ISO, "author": USER, "items": [item]}

    raw = issue(2, "ABC")
    raw["changelog"] = {"total": 3, "maxResults": 1, "histories": [hist(3)]}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/api/3/issue/1002/changelog":
            assert request.url.params["startAt"] == "0"
            return httpx.Response(200, json={"values": [hist(1), hist(2), hist(3)]})
        return make_responder({"ABC": [raw]})(request)

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    conn = JiraConnector(client, ["ABC"])
    records = await collect(conn)
    ids = [r.source_id for r in records if r.entity == "issue_status_change"]
    assert sorted(ids) == ["1002-h1", "1002-h2", "1002-h3"]
    assert len(ids) == 3
    assert (await conn.reconcile())["issue_status_change"] == frozenset(ids)


@pytest.mark.req("REQ-004")
async def test_req004_live_lookup_refuses_moved_issue_and_strips_author(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router, ["ABC", "TAL"], {})
    assert await conn.live_lookup("comments", "ABC-77") == {}  # now in TAL
    assert await conn.live_lookup("comments", "ABC-78") == {}  # now in unselected OTH
    result = await conn.live_lookup("comments", "ABC-2")
    assert result == {"comments": [{"body": "live", "created": ISO, "author_id": "acc-001"}]}


@pytest.mark.req("REQ-004")
async def test_req004_sprint_of_tal_board_on_cross_project_board_is_dropped(
    router: respx.MockRouter,
) -> None:
    base = make_responder({"ABC": [issue(2, "ABC")]})

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/rest/agile/1.0/board/9":
            return httpx.Response(200, json={"id": 9, "location": {"projectKey": "TAL"}})
        if path.endswith("/board/3/sprint"):
            ok = {"id": 8, "name": "Sprint 8", "originBoardId": 3}
            tal = {"id": 9, "name": "Secret sprint", "originBoardId": 9}
            return httpx.Response(200, json={"isLast": True, "values": [ok, tal]})
        return base(request)

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    conn = JiraConnector(client, ["ABC"])
    records = await collect(conn)
    assert [r.source_id for r in records if r.entity == "sprint"] == ["8"]
    assert all("Secret" not in json.dumps(r.payload) for r in records)
    assert (await conn.reconcile())["sprint"] == frozenset({"8"})


@pytest.mark.req("REQ-004")
@pytest.mark.parametrize("status", [403, 404])
async def test_req004_unverifiable_origin_board_drops_sprint_without_failing(
    router: respx.MockRouter, status: int
) -> None:
    base = make_responder({"ABC": [issue(2, "ABC")]})

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/agile/1.0/board/9":
            return httpx.Response(status, json={})
        if request.url.path.endswith("/board/3/sprint"):
            values = [{"id": 8, "originBoardId": 3}, {"id": 9, "originBoardId": 9}]
            return httpx.Response(200, json={"isLast": True, "values": values})
        return base(request)

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    conn = JiraConnector(client, ["ABC"])
    assert [r.source_id for r in await collect(conn) if r.entity == "sprint"] == ["8"]
    assert (await conn.reconcile())["sprint"] == frozenset({"8"})


@pytest.mark.req("REQ-004")
async def test_req004_origin_board_server_error_raises(router: respx.MockRouter) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/agile/1.0/board/9":
            return httpx.Response(500, json={})
        if request.url.path.endswith("/board/3/sprint"):
            return httpx.Response(
                200, json={"isLast": True, "values": [{"id": 9, "originBoardId": 9}]}
            )
        if request.url.path.endswith("/board"):
            return httpx.Response(200, json={"isLast": True, "values": [{"id": 3}]})
        return httpx.Response(200, json={"issues": []})

    CallRecorder(respond).install(router)
    client = SourceClient(
        "jira",
        BASE,
        RequestBudget(
            limit=100,
            window_seconds=60,
        ),
    )
    with pytest.raises(httpx.HTTPStatusError):
        await collect(JiraConnector(client, ["ABC"]))


@pytest.mark.req("REQ-010")
async def test_req010_board_and_sprint_paging_and_sprint_without_origin(
    router: respx.MockRouter,
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        path, start = request.url.path, request.url.params.get("startAt")
        if path == "/rest/agile/1.0/board":
            board = {"id": 3 if start == "0" else 4, "location": {"projectKey": "ABC"}}
            return httpx.Response(200, json={"isLast": start != "0", "values": [board]})
        if path == "/rest/agile/1.0/board/3/sprint":
            # page 2 is empty although isLast is false: the empty-page break must end the loop
            values = [{"id": 1}] if start == "0" else []
            return httpx.Response(200, json={"isLast": False, "values": values})
        if path == "/rest/agile/1.0/board/4/sprint":
            return httpx.Response(
                200, json={"isLast": True, "values": [{"id": 2, "originBoardId": 4}]}
            )
        return httpx.Response(200, json={"issues": []})

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    records = await collect(JiraConnector(client, ["ABC"]))
    assert sorted(r.source_id for r in records if r.entity == "sprint") == ["1", "2"]


@pytest.mark.req("REQ-004")
async def test_req004_live_lookup_pages_all_comments(router: respx.MockRouter) -> None:
    def comment(n: int) -> dict[str, Any]:
        return {"body": f"c{n}", "created": ISO, "author": USER}

    base = make_responder({})

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/comment"):
            start = int(request.url.params["startAt"])
            return httpx.Response(
                200, json={"total": 3, "comments": [comment(n) for n in (1, 2, 3)][start:][:2]}
            )
        return base(request)

    CallRecorder(respond).install(router)
    client = SourceClient("jira", BASE, RequestBudget(limit=100, window_seconds=60))
    result = await JiraConnector(client, ["ABC"]).live_lookup("comments", "ABC-2")
    assert [c["body"] for c in result["comments"]] == ["c1", "c2", "c3"]


def _search(recorder: CallRecorder) -> list[httpx.Request]:
    return [c for c in recorder.calls if c.url.path == "/rest/api/3/search/jql"]


def _two_issues() -> Data:
    return {"ABC": [issue(2, "ABC"), issue(3, "ABC")]}


@pytest.mark.req("REQ-008")
async def test_req008_incremental_sends_a_relative_clause_in_minutes_on_every_page(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router, ["ABC"], _two_issues(), pages=2)
    since = NOW - timedelta(hours=3, minutes=5)
    pages = [p async for p in conn.incremental(None, since)]
    assert [p.next_cursor for p in pages] == ["issues:", "issues:185:t2", None]
    jql = [c.url.params["jql"] for c in _search(recorder)]
    assert len(jql) == 2
    assert all("updated >= -185m" in q for q in jql)


@pytest.mark.req("REQ-008")
async def test_req008_resume_inside_the_window_keeps_the_jql_and_the_token(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router, ["ABC"], _two_issues(), pages=2)
    since = NOW - timedelta(minutes=185)  # now - 185 min == since: still reaches back
    _ = [p async for p in conn.incremental("issues:185:t2", since)]
    (call,) = _search(recorder)
    assert "updated >= -185m" in call.url.params["jql"]
    assert call.url.params["nextPageToken"] == "t2"
    assert not any("agile" in c.url.path for c in recorder.calls)


@pytest.mark.req("REQ-008")
async def test_req008_late_resume_starts_again_from_the_first_page(
    router: respx.MockRouter,
) -> None:
    since = NOW - timedelta(minutes=185)
    late, recorder = build(router, ["ABC"], _two_issues(), pages=2, now=NOW + timedelta(minutes=10))
    _ = [p async for p in late.incremental("issues:185:t2", since)]
    first = _search(recorder)[0]
    assert "nextPageToken" not in first.url.params
    assert "updated >= -195m" in first.url.params["jql"]


@pytest.mark.req("REQ-008")
async def test_req008_old_incremental_cursor_starts_again_from_the_first_page(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router, ["ABC"], _two_issues(), pages=2)
    _ = [p async for p in conn.incremental("issues:t2", NOW - timedelta(minutes=185))]
    first = _search(recorder)[0]
    assert "nextPageToken" not in first.url.params
    assert "updated >= -185m" in first.url.params["jql"]


@pytest.mark.req("REQ-008")
async def test_req008_naive_since_is_rejected(router: respx.MockRouter) -> None:
    conn, _ = build(router, ["ABC"], {})
    with pytest.raises(ValueError, match="timezone-aware"):
        conn.incremental(None, datetime(2026, 11, 30, 10, 0))


@pytest.mark.req("REQ-010")
async def test_req010_list_projects_reads_every_page_of_the_project_search(
    router: respx.MockRouter,
) -> None:
    first = {"values": [{"key": "ABC", "name": "Synthetic"}], "isLast": False}
    last = {"values": [{"key": "TAL", "name": "Excluded"}, {"key": "XYZ"}], "isLast": True}
    router.get("/rest/api/3/project/search").mock(
        side_effect=[httpx.Response(200, json=first), httpx.Response(200, json=last)]
    )
    client = SourceClient("jira", BASE, RequestBudget(limit=10_000, window_seconds=60))
    conn = JiraConnector(client, [])
    assert await conn.list_projects() == [("ABC", "Synthetic"), ("TAL", "Excluded"), ("XYZ", "XYZ")]
