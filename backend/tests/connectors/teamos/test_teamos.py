"""TeamOS connector tests on synthetic Notion payloads; the recorder fails on any write call."""

import json
from collections.abc import Callable, Collection, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from aiad.connectors.teamos import mapping
from aiad.connectors.teamos.connector import (
    MAX_LIVE_BLOCK_PAGES,
    NOTION_VERSION,
    POST_ALLOWLIST,
    TeamOsConnector,
)
from aiad.connectors.teamos.mapping import ALLOWLISTS, client_source_id
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector, RawRecord
from aiad.sync.http import SourceClient
from aiad.sync.raw_writer import filter_payload
from sync.recorder import CallRecorder

BASE = "https://api.notion.com"
PROJECTS_DB = "aaaaaaaa-0000-0000-0000-000000000001"
CLIENTS_DB = "aaaaaaaa-0000-0000-0000-000000000002"
SECOND_DB = "aaaaaaaa-0000-0000-0000-000000000003"
OTHER_DB = "aaaaaaaa-0000-0000-0000-000000000004"
WORKSPACE = {"parent": {"type": "workspace", "workspace": True}}
HR = "bbbbbbbb-0000-0000-0000-000000000001"
HR_PLAIN = HR.replace("-", "")
NOW = datetime.now(UTC)


def uid(n: int) -> str:
    return f"cccccccc-0000-0000-0000-{n:012d}"


def page(
    n: int, parent: dict[str, Any], props: dict[str, Any] | None = None, edited: datetime = NOW
) -> dict[str, Any]:
    return {
        "object": "page",
        "id": uid(n),
        "url": f"https://notion.example.test/p{n}",
        "last_edited_time": edited.isoformat(),
        "parent": parent,
        "properties": {
            "Name": {"type": "title", "title": [{"plain_text": f"Synthetic {n}"}]},
            **(props or {}),
        },
    }


def in_db(db: str) -> dict[str, Any]:
    return {"type": "database_id", "database_id": db}


PROJECT_PROPS = {
    "Client": {"type": "relation", "relation": [{"id": uid(2)}, {"id": HR}]},
    "Status": {"type": "status", "status": {"name": "Active"}},
    "Team": {"type": "people", "people": [{"id": "u-1", "name": "Synthetic Person"}]},
    "Roles": {"type": "multi_select", "multi_select": [{"name": "Lead"}]},
    "Notes": {"type": "rich_text", "rich_text": [{"plain_text": "free text secret"}]},
}
CLIENT_PROPS = {
    "Status": {"type": "select", "select": {"name": "Customer"}},
    "Website": {"type": "url", "url": "https://client.example.test"},
    "Industry": {"type": "select", "select": {"name": "Retail"}},
    "Contact": {"type": "email", "email": "contact@example.test"},
}


def make_responder(
    pages: list[dict[str, Any]],
    nodes: dict[str, dict[str, Any]] | None = None,
    per_page: int = 100,
    block_pages: int = 1,
    block_text: list[dict[str, Any]] | None = None,
    database_errors: dict[str, httpx.Response] | None = None,
    children: dict[str, list[dict[str, Any]]] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    workspace = {"parent": {"type": "workspace", "workspace": True}}
    nodes = {
        PROJECTS_DB.replace("-", ""): workspace,
        CLIENTS_DB.replace("-", ""): workspace,
        **(nodes or {}),
    }

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/users/me":
            return httpx.Response(200, json={"id": "bot"})
        if path == "/v1/search":
            body = json.loads(request.content)
            start = int(body.get("start_cursor") or 0)
            chunk = pages[start : start + per_page]
            more = start + per_page < len(pages)
            return httpx.Response(
                200,
                json={"results": chunk, "has_more": more, "next_cursor": str(start + per_page)},
            )
        if path.endswith("/children") and path.split("/")[-2].replace("-", "") in (children or {}):
            body = (children or {})[path.split("/")[-2].replace("-", "")]
            return httpx.Response(200, json={"results": body, "has_more": False})
        if path.endswith("/children"):
            block = {
                "type": "paragraph",
                "paragraph": {"rich_text": block_text or [{"plain_text": "live text"}]},
            }
            n = int(request.url.params.get("start_cursor") or 1)
            more = n < block_pages
            return httpx.Response(
                200, json={"results": [block], "has_more": more, "next_cursor": str(n + 1)}
            )
        node_id = path.rsplit("/", 1)[1].replace("-", "")
        if path.startswith("/v1/databases/") and node_id in (database_errors or {}):
            return (database_errors or {})[node_id]
        node = nodes.get(node_id)
        if node is None:
            return httpx.Response(404)
        return httpx.Response(200, json=node)

    return respond


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


def build(
    router: respx.MockRouter,
    pages: list[dict[str, Any]],
    excluded: Collection[str] = (),
    nodes: dict[str, dict[str, Any]] | None = None,
    per_page: int = 100,
    block_pages: int = 1,
    block_text: list[dict[str, Any]] | None = None,
    clients_db: str | None = CLIENTS_DB,
    client_property: str = "Client",
    database_errors: dict[str, httpx.Response] | None = None,
    more_dbs: Collection[str] = (),
    client_key_db: str | None = None,
) -> tuple[TeamOsConnector, CallRecorder]:
    recorder = CallRecorder(
        make_responder(pages, nodes, per_page, block_pages, block_text, database_errors),
        allowed_posts=POST_ALLOWLIST,
    )
    recorder.install(router)
    client = SourceClient(
        "notion",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )

    async def load() -> Collection[str]:
        return excluded

    return TeamOsConnector(
        client,
        load,
        projects_database_id=PROJECTS_DB,
        more_projects_database_ids=more_dbs,
        client_key_database_id=client_key_db,
        clients_database_id=clients_db,
        client_property=client_property,
    ), recorder


async def collect(conn: TeamOsConnector, mode: str = "backfill") -> list[RawRecord]:
    args = (None, None) if mode == "incremental" else (None,)
    return [record async for p in getattr(conn, mode)(*args) for record in p.records]


def stored(records: list[RawRecord]) -> list[dict[str, Any]]:
    return [filter_payload(ALLOWLISTS[r.entity], dict(r.payload)) for r in records]


def ids(records: list[RawRecord]) -> set[str]:
    return {r.source_id for r in records}


@pytest.mark.req("REQ-005")
async def test_req005_projects_clients_and_documents_are_stored(router: respx.MockRouter) -> None:
    pages = [
        page(1, in_db(PROJECTS_DB), PROJECT_PROPS),
        page(2, in_db(CLIENTS_DB), CLIENT_PROPS),
        page(3, {"type": "workspace", "workspace": True}),
    ]
    conn, _ = build(router, pages, excluded=[HR])
    records = await collect(conn)
    by_key = {(r.entity, r.source_id): r for r in records}
    assert stored([by_key["project", uid(1).replace("-", "")]])[0] == {
        "name": "Synthetic 1",
        "client_ids": [uid(2).replace("-", "")],
        "status": "Active",
        "team_ids": ["u-1"],
        "roles": ["Lead"],
        "last_edited": pages[0]["last_edited_time"],
        "start_date": None,
        "overview": None,
        "success_criteria": None,
        "business_value": None,
        "links": {
            key: None
            for key in ("prd", "figma", "githubBackend", "githubFrontend", "board")
            + ("sharedFolder", "teamsChannel")
        },
    }
    client = stored([by_key["client", uid(2).replace("-", "")]])[0]
    assert (client["name"], client["status"], client["industry"]) == (
        "Synthetic 2",
        "Customer",
        "Retail",
    )
    docs = {r.source_id for r in records if r.entity == "document"}
    assert docs == {uid(n).replace("-", "") for n in (1, 2, 3)}
    assert isinstance(conn, Connector)


@pytest.mark.req("REQ-077")
async def test_req077_free_text_names_and_emails_are_not_stored(router: respx.MockRouter) -> None:
    pages = [page(1, in_db(PROJECTS_DB), PROJECT_PROPS), page(2, in_db(CLIENTS_DB), CLIENT_PROPS)]
    conn, _ = build(router, pages)
    dumped = json.dumps(stored(await collect(conn)))
    for text in ("free text secret", "Synthetic Person", "contact@example.test"):
        assert text not in dumped


@pytest.mark.req("REQ-057")
async def test_req057_excluded_page_stores_nothing_and_links_are_dropped(
    router: respx.MockRouter,
) -> None:
    hr_page = page(9, in_db(CLIENTS_DB), CLIENT_PROPS)
    hr_page["id"] = HR
    pages = [hr_page, page(1, in_db(PROJECTS_DB), PROJECT_PROPS)]
    conn, _ = build(router, pages, excluded=[HR_PLAIN.upper()])
    records = await collect(conn)
    assert HR_PLAIN not in json.dumps([dict(r.payload) for r in records])
    assert HR_PLAIN not in ids(records)
    assert all(
        r.payload["name" if r.entity != "document" else "title"] != "Synthetic 9" for r in records
    )
    assert ids(records) == {uid(1).replace("-", "")}


@pytest.mark.req("REQ-057")
async def test_req057_child_of_excluded_page_is_skipped(router: respx.MockRouter) -> None:
    child = page(4, {"type": "page_id", "page_id": HR})
    deep = page(5, {"type": "page_id", "page_id": uid(4)})
    in_block = page(6, {"type": "block_id", "block_id": "dddddddd-0000-0000-0000-000000000001"})
    nodes = {
        uid(4).replace("-", ""): child,
        "dddddddd000000000000000000000001": {"parent": {"type": "page_id", "page_id": HR}},
    }
    conn, _ = build(router, [child, deep, in_block, page(7, {"type": "workspace"})], [HR], nodes)
    assert ids(await collect(conn)) == {uid(7).replace("-", "")}


@pytest.mark.req("REQ-057")
async def test_req057_unverifiable_ancestor_fails_closed(router: respx.MockRouter) -> None:
    orphan = page(4, {"type": "page_id", "page_id": uid(40)})  # parent not readable: 404
    odd = page(5, {"type": "teamspace", "teamspace_id": uid(41)})
    conn, _ = build(router, [orphan, odd])
    assert await collect(conn) == []


@pytest.mark.req("REQ-057")
async def test_req057_clean_ancestor_chain_is_kept_and_cached(router: respx.MockRouter) -> None:
    parent = {"parent": {"type": "workspace", "workspace": True}}
    nodes = {uid(40).replace("-", ""): parent}
    pages = [page(n, {"type": "page_id", "page_id": uid(40)}) for n in (1, 2)]
    conn, recorder = build(router, pages, nodes=nodes)
    assert len(await collect(conn)) == 2
    assert sum(c.url.path.startswith("/v1/pages/") for c in recorder.calls) == 1


@pytest.mark.req("REQ-057")
async def test_req057_list_is_reloaded_on_each_run(router: respx.MockRouter) -> None:
    pages = [page(1, {"type": "workspace"})]
    conn, _ = build(router, pages)
    assert len(await collect(conn)) == 1
    conn._load_excluded = _loader([uid(1)])  # noqa: SLF001
    assert await collect(conn) == []
    assert all(not v for v in (await conn.reconcile()).values())


def _loader(values: list[str]) -> Callable[[], Any]:
    async def load() -> Collection[str]:
        return values

    return load


@pytest.mark.req("REQ-005")
async def test_req005_unshared_page_is_never_requested_or_stored(router: respx.MockRouter) -> None:
    # Notion search returns shared pages only; the connector never reads a page by ID in a run.
    conn, recorder = build(router, [page(1, {"type": "workspace"})])
    records = await collect(conn)
    assert ids(records) == {uid(1).replace("-", "")}
    assert {c.url.path for c in recorder.calls} == {"/v1/search"}


@pytest.mark.req("REQ-005")
async def test_req005_trashed_pages_are_skipped_and_paging_follows_cursor(
    router: respx.MockRouter,
) -> None:
    trashed = {**page(3, {"type": "workspace"}), "in_trash": True}
    pages = [page(1, {"type": "workspace"}), trashed, page(2, {"type": "workspace"})]
    conn, recorder = build(router, pages, per_page=1)
    cursors = [p.next_cursor async for p in conn.backfill(None)]
    assert cursors == ["1", "2", None]
    assert len([c for c in recorder.calls if c.url.path == "/v1/search"]) == 3


@pytest.mark.req("REQ-005")
async def test_req005_incremental_stops_at_old_pages(router: respx.MockRouter) -> None:
    old = NOW - timedelta(days=30)
    pages = [page(1, {"type": "workspace"}), page(2, {"type": "workspace"}, edited=old)]
    conn, _ = build(router, pages)
    assert ids(await collect(conn, "incremental")) == {uid(1).replace("-", "")}
    assert len(await collect(conn, "backfill")) == 2


@pytest.mark.req("REQ-057")
async def test_req057_reconcile_lists_only_kept_pages(router: respx.MockRouter) -> None:
    pages = [page(1, in_db(PROJECTS_DB), PROJECT_PROPS), page(2, {"type": "workspace"})]
    conn, _ = build(router, pages, excluded=[uid(2)])
    result = await conn.reconcile()
    assert result["project"] == {uid(1).replace("-", "")}
    assert result["document"] == {uid(1).replace("-", "")}
    assert result["client"] == frozenset()


@pytest.mark.req("REQ-057")
@pytest.mark.parametrize("flag", ["in_trash", "archived"])
async def test_req057_live_lookup_answers_nothing_for_trashed_pages(
    router: respx.MockRouter, flag: str
) -> None:
    gone = {**page(1, {"type": "workspace"}), flag: True}
    conn, _ = build(router, [], nodes={uid(1).replace("-", ""): gone})
    assert await conn.live_lookup("page", uid(1)) == {}


@pytest.mark.req("REQ-057")
async def test_req057_live_lookup_answers_nothing_for_excluded_pages(
    router: respx.MockRouter,
) -> None:
    ok = page(1, {"type": "workspace"})
    child = page(4, {"type": "page_id", "page_id": HR})
    nodes = {uid(1).replace("-", ""): ok, uid(4).replace("-", ""): child}
    conn, _ = build(router, [], excluded=[HR], nodes=nodes)
    assert (await conn.live_lookup("page", uid(1)))["text"] == "live text"
    assert await conn.live_lookup("page", HR) == {}
    assert await conn.live_lookup("page", uid(4)) == {}
    assert await conn.live_lookup("page", uid(99)) == {}
    assert await conn.live_lookup("page", "not-an-id") == {}
    assert await conn.live_lookup("comments", uid(1)) == {}


@pytest.mark.req("REQ-005")
async def test_req005_connection_check_and_bad_database_id(router: respx.MockRouter) -> None:
    conn, _ = build(router, [])
    assert (await conn.check_access()).ok is True
    assert conn.describe().entities == ALLOWLISTS
    with pytest.raises(ValueError, match="page ID"):
        TeamOsConnector(
            conn._client,  # noqa: SLF001
            _loader([]),
            projects_database_id="nope",
            clients_database_id=CLIENTS_DB,
        )


@pytest.mark.req("REQ-005")
async def test_req005_database_under_unshared_page_is_dropped(router: respx.MockRouter) -> None:
    # Fail closed: the parent page answers 404, so the excluded-pages check cannot clear it.
    unshared = {"type": "page_id", "page_id": uid(50)}
    nodes = {PROJECTS_DB.replace("-", ""): {"parent": unshared}}
    pages = [page(1, in_db(PROJECTS_DB), PROJECT_PROPS), page(2, in_db(CLIENTS_DB), CLIENT_PROPS)]
    conn, _ = build(router, pages, nodes=nodes)
    assert ids(await collect(conn)) == {uid(2).replace("-", "")}


@pytest.mark.req("REQ-057")
async def test_req057_chain_deeper_than_the_cap_fails_closed(router: respx.MockRouter) -> None:
    nodes: dict[str, dict[str, Any]] = {
        uid(100 + n).replace("-", ""): {"parent": {"type": "page_id", "page_id": uid(101 + n)}}
        for n in range(11)
    }
    nodes[uid(111).replace("-", "")] = {"parent": {"type": "workspace", "workspace": True}}
    deep = page(4, {"type": "page_id", "page_id": uid(100)})
    conn, _ = build(router, [deep], nodes=nodes)
    assert await collect(conn) == []


@pytest.mark.req("REQ-005")
def test_req005_notion_version_is_pinned() -> None:
    assert NOTION_VERSION == "2022-06-28"


@pytest.mark.req("REQ-057")
async def test_req057_unparseable_excluded_id_fails_the_run(router: respx.MockRouter) -> None:
    conn, _ = build(router, [page(1, {"type": "workspace"})], excluded=["not-an-id"])
    with pytest.raises(ValueError, match="page ID"):
        await collect(conn)


@pytest.mark.req("REQ-005")
async def test_req005_live_lookup_follows_blocks_and_flags_truncation(
    router: respx.MockRouter,
) -> None:
    ok = page(1, {"type": "workspace"})
    nodes = {uid(1).replace("-", ""): ok}
    conn, _ = build(router, [], nodes=nodes, block_pages=3)
    result = await conn.live_lookup("page", uid(1))
    assert result["text"].count("live text") == 3
    assert result["truncated"] is False
    router.reset()
    conn, _ = build(router, [], nodes=nodes, block_pages=MAX_LIVE_BLOCK_PAGES + 2)
    result = await conn.live_lookup("page", uid(1))
    assert result["text"].count("live text") == MAX_LIVE_BLOCK_PAGES
    assert result["truncated"] is True


def _mention(kind: str, target: str, text: str) -> dict[str, Any]:
    body = {"type": kind, kind: {"id": target}}
    return {"type": "mention", "plain_text": text, "mention": body}


HIDDEN_TITLE = "Salary review Jane Doe"
HR_CHILD = uid(60)
UNREADABLE = uid(61)  # not in the fake workspace: answers 404


@pytest.mark.req("REQ-057")
@pytest.mark.parametrize(
    "mention",
    [
        _mention("page", HR_CHILD, HIDDEN_TITLE),
        _mention("database", uid(62), HIDDEN_TITLE),
        _mention("page", UNREADABLE, HIDDEN_TITLE),
        _mention("page", HR, HIDDEN_TITLE),
    ],
    ids=["child-of-excluded", "database", "target-404", "excluded"],
)
async def test_req057_mentions_never_carry_a_target_title(
    router: respx.MockRouter, mention: dict[str, Any]
) -> None:
    title = [{"plain_text": "See "}, mention, {"type": "text", "plain_text": " done"}]
    doc = page(1, {"type": "workspace"})
    doc["properties"]["Name"]["title"] = title
    child = page(60, {"type": "page_id", "page_id": HR})
    nodes = {uid(1).replace("-", ""): doc, HR_CHILD.replace("-", ""): child}
    conn, _ = build(router, [doc], excluded=[HR], nodes=nodes, block_text=title)
    records = await collect(conn)
    assert records
    assert "Salary" not in json.dumps([dict(r.payload) for r in records])
    assert all(
        r.payload.get("name", r.payload.get("title")) == "See [mention] done" for r in records
    )
    live = await conn.live_lookup("page", uid(1))
    assert HIDDEN_TITLE not in json.dumps(live)
    assert live["text"] == "See [mention] done"


@pytest.mark.req("REQ-057")
def test_req057_date_mentions_are_kept() -> None:
    date = {"type": "mention", "plain_text": "2026-01-05", "mention": {"type": "date"}}
    assert mapping.plain_text([date]) == "2026-01-05"


@pytest.mark.req("REQ-008")
async def test_req008_incremental_stops_at_the_first_page_edited_before_since(
    router: respx.MockRouter,
) -> None:
    pages = [
        page(1, {"type": "workspace"}, edited=NOW - timedelta(hours=1)),
        page(2, {"type": "workspace"}, edited=NOW - timedelta(hours=3)),
        page(3, {"type": "workspace"}, edited=NOW - timedelta(hours=1)),
    ]
    conn, _ = build(router, pages)
    since = NOW - timedelta(hours=2)
    found = [r async for p in conn.incremental(None, since) for r in p.records]
    assert ids(found) == {uid(1).replace("-", "")}
    with pytest.raises(ValueError, match="timezone-aware"):
        conn.incremental(None, datetime(2026, 11, 30, 10, 0))


def _client_prop(kind: str, value: Any, name: str = "Client") -> dict[str, Any]:
    return {name: {"type": kind, kind: value}}


def _text(value: str) -> list[dict[str, Any]]:
    return [{"plain_text": value}]


@pytest.mark.req("REQ-030")
@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("select", {"name": "Acme GmbH"}),
        ("multi_select", [{"name": "Acme GmbH"}]),
        ("rich_text", _text(" Acme GmbH ")),
        ("title", _text("Acme GmbH")),
    ],
)
async def test_req030_client_name_of_each_property_type_becomes_a_client(
    router: respx.MockRouter, kind: str, value: Any
) -> None:
    pages = [page(1, in_db(PROJECTS_DB), _client_prop(kind, value))]
    conn, _ = build(router, pages, clients_db=None)
    records = await collect(conn)
    clients = [r for r in records if r.entity == "client"]
    project = next(r for r in records if r.entity == "project")
    assert [r.payload["name"] for r in clients] == ["Acme GmbH"]
    assert project.payload["client_ids"] == [clients[0].source_id]
    assert "client_names" not in stored([project])[0]


@pytest.mark.req("REQ-030")
async def test_req030_names_that_differ_in_case_and_spaces_are_one_client(
    router: respx.MockRouter,
) -> None:
    pages = [
        page(1, in_db(PROJECTS_DB), _client_prop("rich_text", _text("Acme GmbH"))),
        page(2, in_db(PROJECTS_DB), _client_prop("rich_text", _text(" acme  gmbh"))),
        page(3, in_db(PROJECTS_DB), _client_prop("rich_text", _text("  "))),
    ]
    conn, _ = build(router, pages, clients_db=None)
    records = await collect(conn)
    clients = [r for r in records if r.entity == "client"]
    assert {r.source_id for r in clients} and len({r.source_id for r in clients}) == 1
    assert {r.payload["name"] for r in clients} == {"Acme GmbH"}
    projects = [r for r in records if r.entity == "project"]
    assert all(
        p.payload["client_ids"] == [clients[0].source_id] or not p.payload["client_ids"]
        for p in projects
    )
    assert sum(1 for p in projects if p.payload["client_ids"]) == 2


@pytest.mark.req("REQ-005")
async def test_req005_relation_clients_still_work_with_a_clients_database(
    router: respx.MockRouter,
) -> None:
    pages = [page(1, in_db(PROJECTS_DB), PROJECT_PROPS), page(2, in_db(CLIENTS_DB), CLIENT_PROPS)]
    conn, _ = build(router, pages)
    records = await collect(conn)
    assert [r.source_id for r in records if r.entity == "client"] == [uid(2).replace("-", "")]


@pytest.mark.req("REQ-005")
async def test_req005_client_property_name_is_configurable(router: respx.MockRouter) -> None:
    props = {**_client_prop("select", {"name": "Acme GmbH"}, "Kunde")}
    pages = [page(1, in_db(PROJECTS_DB), props)]
    default, _ = build(router, pages, clients_db=None)
    assert not [r for r in await collect(default) if r.entity == "client"]
    named, _ = build(router, pages, clients_db=None, client_property="Kunde")
    assert [r.payload["name"] for r in await collect(named) if r.entity == "client"] == [
        "Acme GmbH"
    ]


@pytest.mark.req("REQ-057")
async def test_req057_excluded_project_row_stores_no_client_name(router: respx.MockRouter) -> None:
    props = _client_prop("select", {"name": "Hidden Client"})
    pages = [page(1, in_db(PROJECTS_DB), props)]
    conn, _ = build(router, pages, excluded=[uid(1)], clients_db=None)
    records = await collect(conn)
    assert records == []


@pytest.mark.req("REQ-057")
async def test_req057_reconcile_keeps_a_client_only_while_a_row_names_it(
    router: respx.MockRouter,
) -> None:
    both = [
        page(1, in_db(PROJECTS_DB), _client_prop("select", {"name": "Acme GmbH"})),
        page(2, in_db(PROJECTS_DB), _client_prop("select", {"name": "Beta AG"})),
    ]
    conn, _ = build(router, both, clients_db=None)
    before = (await conn.reconcile())["client"]
    assert len(before) == 2
    conn, _ = build(router, both[:1], clients_db=None)
    after = (await conn.reconcile())["client"]
    assert len(after) == 1
    assert after < before


@pytest.mark.req("REQ-057")
async def test_req057_a_mention_in_the_client_cell_makes_no_client(
    router: respx.MockRouter,
) -> None:
    mention = [{"plain_text": "Hidden Page", "mention": {"type": "page", "page": {"id": HR}}}]
    pages = [
        page(1, in_db(PROJECTS_DB), _client_prop("rich_text", mention)),
        page(2, in_db(PROJECTS_DB), _client_prop("rich_text", [*_text("Acme "), *mention])),
    ]
    conn, _ = build(router, pages, clients_db=None)
    records = await collect(conn)
    assert not [r for r in records if r.entity == "client"]
    assert "Hidden Page" not in json.dumps([dict(r.payload) for r in records])


@pytest.mark.req("REQ-005")
async def test_req005_test_connection_names_the_field_that_is_a_page(
    router: respx.MockRouter,
) -> None:
    page_id = PROJECTS_DB.replace("-", "")
    conn, _ = build(
        router,
        [],
        database_errors={
            page_id: httpx.Response(400, json={"message": "Provided ID is a page, not a database."})
        },
    )
    check = await conn.check_access()
    assert (check.failure_class, check.entity) == ("not_a_database", "the projects database")
    assert check.readable == ("pages",)


@pytest.mark.req("REQ-005")
async def test_req005_rows_of_each_projects_database_are_projects_and_one_name_is_one_client(
    router: respx.MockRouter,
) -> None:
    acme = _client_prop("rich_text", _text("Acme GmbH"))
    pages = [
        page(1, in_db(PROJECTS_DB), acme),
        page(2, in_db(SECOND_DB), acme),
        page(3, in_db(OTHER_DB), acme),
    ]
    nodes = {db.replace("-", ""): WORKSPACE for db in (SECOND_DB, OTHER_DB)}
    conn, _ = build(router, pages, nodes=nodes, clients_db=None, more_dbs=[SECOND_DB])
    records = await collect(conn)
    projects = {r.source_id: r.payload for r in records if r.entity == "project"}
    assert set(projects) == {uid(n).replace("-", "") for n in (1, 2)}
    assert {tuple(p["client_ids"]) for p in projects.values()} == {
        (client_source_id(PROJECTS_DB.replace("-", ""), "Acme GmbH"),)
    }
    # The reconcile lists the same IDs, so the rows of the second database stay.
    assert (await conn.reconcile())["project"] == frozenset(projects)


@pytest.mark.req("REQ-005")
async def test_req005_the_client_key_keeps_its_database_when_the_first_one_changes(
    router: respx.MockRouter,
) -> None:
    pages = [page(1, in_db(PROJECTS_DB), _client_prop("rich_text", _text("Acme GmbH")))]
    conn, _ = build(router, pages, clients_db=None, client_key_db=SECOND_DB)
    clients = [r.source_id for r in await collect(conn) if r.entity == "client"]
    assert clients == [client_source_id(SECOND_DB.replace("-", ""), "Acme GmbH")]


@pytest.mark.req("REQ-005")
async def test_req005_test_connection_reads_each_projects_database_once(
    router: respx.MockRouter,
) -> None:
    missing = {SECOND_DB.replace("-", ""): httpx.Response(404)}
    conn, _ = build(router, [], database_errors=missing, more_dbs=[PROJECTS_DB, SECOND_DB])
    check = await conn.check_access()
    assert (check.failure_class, check.entity) == ("permission_missing", "projects database 2")
    assert check.readable == ("pages", "the projects database")


@pytest.mark.req("REQ-005")
async def test_req005_test_connection_rejects_an_unknown_clients_database(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router, [], database_errors={CLIENTS_DB.replace("-", ""): httpx.Response(404)})
    check = await conn.check_access()
    assert (check.failure_class, check.entity) == ("permission_missing", "the clients database")
    assert check.readable == ("pages", "the projects database")


@pytest.mark.req("REQ-005")
async def test_req005_test_connection_without_clients_database_checks_only_projects(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router, [], clients_db=None)
    assert (await conn.check_access()).ok is True
    assert not any(CLIENTS_DB.replace("-", "") in str(call) for call in router.calls)


@pytest.mark.req("REQ-005")
async def test_req005_a_generic_not_found_is_not_reported_as_a_page(
    router: respx.MockRouter,
) -> None:
    body = {
        "code": "object_not_found",
        "message": "Could not find database with ID. Make sure the relevant pages and databases "
        "are shared with your integration.",
    }
    conn, _ = build(
        router, [], database_errors={PROJECTS_DB.replace("-", ""): httpx.Response(404, json=body)}
    )
    check = await conn.check_access()
    assert (check.failure_class, check.entity) == ("permission_missing", "the projects database")


@pytest.mark.req("REQ-005")
async def test_req005_test_connection_with_no_configured_id_checks_no_database(
    router: respx.MockRouter,
) -> None:
    from aiad.sync.factories import ConnectorSetup, notion_factory

    async def no_pages() -> Collection[str]:
        return ()

    router.post("/v1/search").respond(200, json={"results": [], "has_more": False})
    setup = ConnectorSetup(
        "notion",
        BASE,
        {"secret": "s"},
        RequestBudget(limit=100, window_seconds=60),
        {},
        no_pages,
        for_sync=False,
    )
    async with notion_factory(setup) as connector:
        assert (await connector.check_access()).readable == ("pages",)
    assert [call.request.url.path for call in router.calls] == ["/v1/search"]
