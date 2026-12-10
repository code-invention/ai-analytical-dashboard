"""TeamOS database list and pasted-link resolve (AIAD-371): synthetic Notion payloads only."""

import json
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import respx
import structlog

from admin import test_credentials as support
from aiad.admin import connectors
from aiad.admin.access_messages import LINK_FAILURES
from aiad.connectors.teamos.connector import NOTION_VERSION, POST_ALLOWLIST, TeamOsConnector
from aiad.sync.budget import RequestBudget
from aiad.sync.factories import ConnectorSetup
from aiad.sync.http import RateLimitedError, SourceClient

BASE = "https://api.notion.com"
LIST = "/api/admin/connectors/teamos/databases"
RESOLVE = "/api/admin/connectors/teamos/resolve-link"


def nid(char: str) -> str:
    return char * 32


PARENT, HR, CHILD, UNREADABLE = nid("1"), nid("2"), nid("3"), nid("4")
WORKSPACE = {"type": "workspace", "workspace": True}
SECRETS = ("Secret Child", "Secret Db", "Secret Grand Db", "Unreadable Db", nid("5"), nid("6"))


def page(title: str, parent: dict[str, Any]) -> dict[str, Any]:
    prop = {"type": "title", "title": [{"plain_text": title}]}
    return {"object": "page", "parent": parent, "properties": {"Name": prop}}


def database(char: str, title: str, parent: dict[str, Any]) -> dict[str, Any]:
    return {
        "object": "database",
        "id": nid(char),
        "title": [{"plain_text": title}],
        "parent": parent,
    }


def under(page_id: str) -> dict[str, Any]:
    return {"type": "page_id", "page_id": page_id}


NODES = {
    PARENT: page("Synthetic Parent", WORKSPACE),
    HR: page("Hidden Hr", WORKSPACE),
    CHILD: page("Secret Child", under(HR)),
}
DATABASES = [
    database("a", "zeta", under(PARENT)),
    database("b", "Alpha", WORKSPACE),
    database("c", "Mid", under(PARENT)),
    database("5", "Secret Db", under(HR)),
    database("6", "Secret Grand Db", under(CHILD)),
    database("7", "Unreadable Db", under(UNREADABLE)),
]


class Notion:
    """Fake Notion transport: answers from dicts and records every request."""

    def __init__(self, databases: list[dict[str, Any]], nodes: dict[str, Any]) -> None:
        self.databases = databases
        self.nodes = nodes
        self.calls: list[httpx.Request] = []
        self.statuses: dict[str, int] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        if path == "/v1/search":
            start = int(json.loads(request.content).get("start_cursor") or 0)
            chunk = self.databases[start : start + 100]
            more = start + 100 < len(self.databases)
            body = {"results": chunk, "has_more": more, "next_cursor": str(start + 100)}
            return httpx.Response(200, json=body)
        node_id = path.rsplit("/", 1)[1]
        if node_id in self.statuses:
            return httpx.Response(self.statuses[node_id], json={"message": "Rejected."})
        node = self.nodes.get(node_id)
        if node is None:
            return httpx.Response(404, json={"message": "Could not find it."})
        if path.startswith("/v1/databases/") and node["object"] == "page":
            return httpx.Response(400, json={"message": f"Provided ID {node_id} is a page."})
        return httpx.Response(200, json=node)

    def read(self, node_id: str) -> bool:
        return any(call.url.path.endswith(node_id) for call in self.calls)


@pytest.fixture
def notion() -> Iterator[Notion]:
    fake = Notion(DATABASES, {**NODES, **{d["id"]: d for d in DATABASES}})
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(side_effect=fake)
        yield fake


def serve(monkeypatch: pytest.MonkeyPatch, error: Exception | None = None) -> Callable[[], None]:
    async def load() -> list[str]:
        return [HR]

    @asynccontextmanager
    async def factory(_: ConnectorSetup) -> AsyncIterator[TeamOsConnector]:
        if error:
            raise error
        headers = {"Notion-Version": NOTION_VERSION}
        budget = RequestBudget(limit=10_000, window_seconds=60)
        async with SourceClient(
            "notion", BASE, budget, post_allowlist=POST_ALLOWLIST, headers=headers
        ) as client:
            yield TeamOsConnector(client, load, projects_database_id=nid("0"))

    async def prepared(*_: Any, **__: Any) -> tuple[Any, ConnectorSetup]:
        return factory, ConnectorSetup("notion", BASE, {}, RequestBudget(limit=1, window_seconds=1))

    monkeypatch.setattr(connectors, "_connector_setup", prepared)
    return lambda: None


@pytest.mark.req("REQ-091")
@pytest.mark.req("REQ-090")
@pytest.mark.parametrize(
    ("status", "failure"),
    [(401, "access_rejected"), (403, "not_readable"), (404, "not_readable")],
)
async def test_req091_notion_status_on_the_database_read_sets_the_failure_class(
    notion: Notion, monkeypatch: pytest.MonkeyPatch, status: int, failure: str
) -> None:
    notion.statuses[nid("9")] = status
    serve(monkeypatch)
    async with support._client(support._app()) as client:
        response = await client.post(RESOLVE, json={"url": f"https://notion.so/P-{nid('9')}"})
    assert response.status_code == 422
    assert response.json()["failureClass"] == failure
    assert response.json()["message"] == LINK_FAILURES[failure]
    assert str(status) not in response.json()["message"]


@pytest.mark.req("REQ-057")
@pytest.mark.req("REQ-091")
async def test_req091_list_is_sorted_with_parents_and_holds_nothing_of_excluded_databases(
    notion: Notion, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    serve(monkeypatch)
    app = support._app()
    with structlog.testing.capture_logs() as logs:
        async with support._client(app) as client:
            response = await client.get(LIST)
    assert response.status_code == 200
    assert response.json() == {
        "databases": [
            {"id": nid("b"), "title": "Alpha", "parentTitle": None},
            {"id": nid("c"), "title": "Mid", "parentTitle": "Synthetic Parent"},
            {"id": nid("a"), "title": "zeta", "parentTitle": "Synthetic Parent"},
        ],
        "truncated": False,
    }
    # Excluded and unreadable ancestors (fail closed) are skipped; the excluded page is never read.
    assert not notion.read(HR)
    assert {"event": "teamos_databases_listed", "skipped": 3, "log_level": "info"} in logs
    for secret in SECRETS:
        assert secret not in response.text
        assert secret not in str(logs)
        assert secret not in caplog.text


@pytest.mark.req("REQ-091")
async def test_req091_no_database_gives_an_empty_list(
    notion: Notion, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(monkeypatch)
    notion.databases = []
    async with support._client(support._app()) as client:
        response = await client.get(LIST)
    assert response.json() == {"databases": [], "truncated": False}


@pytest.mark.req("REQ-091")
async def test_req091_the_list_stops_at_500_databases_and_says_so(
    notion: Notion, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(monkeypatch)
    notion.databases = [database("a", f"Db {n:03}", WORKSPACE) for n in range(501)]
    async with support._client(support._app()) as client:
        body = (await client.get(LIST)).json()
    assert len(body["databases"]) == 500
    assert body["truncated"] is True


@pytest.mark.req("REQ-091")
@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (f"https://www.notion.so/ws/Projects-{nid('a')}?v={nid('9')}#x", nid("a")),
        (f"https://acme.notion.site/{nid('b')}?v={nid('9')}", nid("b")),
        ("https://notion.so/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", nid("a")),
    ],
)
async def test_req091_a_database_link_gives_the_id_and_title_and_calls_notion_only(
    notion: Notion, monkeypatch: pytest.MonkeyPatch, url: str, expected: str
) -> None:
    serve(monkeypatch)
    async with support._client(support._app()) as client:
        response = await client.post(RESOLVE, json={"url": url})
    assert response.status_code == 200
    assert response.json()["id"] == expected
    assert {call.url.host for call in notion.calls} == {"api.notion.com"}


@pytest.mark.req("REQ-091")
@pytest.mark.parametrize(
    ("url", "failure"),
    [
        (f"https://notion.so/Page-{nid('1')}", "not_a_database"),
        (f"https://evil.example/Projects-{nid('a')}", "not_notion_link"),
        (f"http://notion.so/Projects-{nid('a')}", "not_notion_link"),
        (f"https://notion.so.evil.example/{nid('a')}", "not_notion_link"),
        ("https://notion.so/no-id-here", "not_notion_link"),
        ("just text", "not_notion_link"),
        (f"https://notion.so/Projects-{nid('8')}", "not_readable"),
        (f"https://notion.so/Projects-{nid('5')}", "excluded_page"),
        (f"https://notion.so/Projects-{nid('6')}", "excluded_page"),
    ],
)
async def test_req091_a_bad_link_is_422_with_its_class_and_message(
    notion: Notion, monkeypatch: pytest.MonkeyPatch, url: str, failure: str
) -> None:
    serve(monkeypatch)
    async with support._client(support._app()) as client:
        response = await client.post(RESOLVE, json={"url": url})
    assert response.status_code == 422
    assert response.json()["failureClass"] == failure
    assert response.json()["message"] == LINK_FAILURES[failure]
    assert {call.url.host for call in notion.calls} <= {"api.notion.com"}
    assert not notion.read(HR)


@pytest.mark.req("REQ-057")
async def test_req057_a_link_under_an_excluded_page_answers_no_title(
    notion: Notion, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(monkeypatch)
    async with support._client(support._app()) as client:
        direct = await client.post(RESOLVE, json={"url": f"https://notion.so/{nid('5')}"})
        grand = await client.post(RESOLVE, json={"url": f"https://notion.so/{nid('6')}"})
    for response in (direct, grand):
        assert response.status_code == 422
        assert "Secret" not in response.text


@pytest.mark.req("REQ-091")
@pytest.mark.parametrize("route", [("get", LIST), ("post", RESOLVE)])
async def test_req091_a_rate_limit_is_503_and_a_non_admin_is_403(
    notion: Notion, monkeypatch: pytest.MonkeyPatch, route: tuple[str, str]
) -> None:
    method, path = route
    body = {"url": f"https://notion.so/{nid('a')}"} if method == "post" else None
    serve(monkeypatch, RateLimitedError("synthetic"))
    async with support._client(support._app()) as client:
        assert (await client.request(method, path, json=body)).status_code == 503
    async with support._client(support._app(roles=("member",))) as client:
        assert (await client.request(method, path, json=body)).status_code == 403


@pytest.mark.req("REQ-091")
async def test_req091_another_failure_is_502_and_logs_the_class_only(
    notion: Notion, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(monkeypatch, RuntimeError("Secret Db"))
    app = support._app()
    with structlog.testing.capture_logs() as logs:
        async with support._client(app) as client:
            response = await client.get(LIST)
    assert response.status_code == 502
    assert "Secret Db" not in str(logs) + response.text
