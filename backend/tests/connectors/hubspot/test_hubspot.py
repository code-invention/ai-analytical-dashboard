"""HubSpot connector tests on synthetic payloads; the recorder fails on any write call."""

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from aiad.connectors.hubspot.connector import POST_ALLOWLIST, HubSpotConnector
from aiad.connectors.hubspot.mapping import ALLOWLISTS, pipeline_stages
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector, RawRecord
from aiad.sync.http import SourceClient
from aiad.sync.raw_writer import filter_payload
from sync.recorder import CallRecorder

BASE = "https://api.hubapi.com"
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
STAMP = "2026-11-01T09:00:00.000Z"

OWNER = {
    "id": "501",
    "firstName": "Synthetic",
    "lastName": "Owner",
    "email": "owner@example.test",
    "userId": 9001,
    "archived": False,
}
COMPANY = {
    "id": "11",
    "updatedAt": STAMP,
    "properties": {
        "name": "Synthetic Co",
        "domain": "synthetic.example.test",
        "industry": "SOFTWARE",
        "phone": "+00 000 0000",
        "description": "free text",
    },
}
DEAL = {
    "id": "21",
    "updatedAt": STAMP,
    "properties": {
        "dealname": "Synthetic Deal",
        "pipeline": "default",
        "dealstage": "proposal",
        "amount": "12000.50",
        "closedate": "2026-12-15T00:00:00.000Z",
        "hubspot_owner_id": "501",
        "hs_is_closed": "false",
        "hs_is_closed_won": "false",
        "description": "free text",
    },
    "associations": {"companies": {"results": [{"id": "11", "type": "deal_to_company"}]}},
    # Never requested, but a real payload could carry them.
    "contacts": [{"email": "contact@example.test", "phone": "+00 111"}],
    "notes": [{"body": "private note"}],
    "emails": [{"subject": "private subject"}],
}
PIPELINE = {
    "id": "default",
    "label": "Sales Pipeline",
    "displayOrder": 0,
    "archived": False,
    "stages": [
        {
            "id": "proposal",
            "label": "Proposal sent",
            "displayOrder": 1,
            "archived": False,
            "metadata": {"isClosed": "false", "probability": "0.4"},
        },
        {"id": "closedwon", "label": " Closed won ", "displayOrder": 2, "archived": False},
        {"id": "oldstage", "label": "Old stage", "displayOrder": 3, "archived": True},
    ],
}


def page(rows: list[dict[str, Any]], after: str | None = None) -> httpx.Response:
    body: dict[str, Any] = {"results": rows}
    if after:
        body["paging"] = {"next": {"after": after}}
    return httpx.Response(200, json=body)


def respond(request: httpx.Request) -> httpx.Response:
    path, params = request.url.path, dict(request.url.params)
    if path == "/crm/v3/pipelines/deals":
        return page([PIPELINE])
    if path == "/crm/v3/owners":
        return page([OWNER])
    if path == "/crm/v3/objects/companies":
        return page([COMPANY])
    if path == "/crm/v3/objects/deals":
        if "after" not in params:
            return page([DEAL], after="p2")
        second = {**DEAL, "id": "22", "associations": {}}
        return page([second])
    if path in ("/crm/v3/objects/companies/search", "/crm/v3/objects/deals/search"):
        row = (
            COMPANY
            if "companies" in path
            else {k: v for k, v in DEAL.items() if k != "associations"}
        )
        return page([row])
    if path.startswith("/crm/v4/objects/deals/") and path.endswith("/associations/companies"):
        return page([{"toObjectId": 11}])
    return httpx.Response(404)


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


def build(router: respx.MockRouter) -> tuple[HubSpotConnector, CallRecorder]:
    recorder = CallRecorder(respond, allowed_posts=POST_ALLOWLIST)
    recorder.install(router)
    client = SourceClient(
        "hubspot",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )
    return HubSpotConnector(client, clock=lambda: NOW), recorder


async def collect(conn: HubSpotConnector, mode: str = "backfill") -> list[RawRecord]:
    args = (None, None) if mode == "incremental" else (None,)
    return [r async for p in getattr(conn, mode)(*args) for r in p.records]


def stored(records: list[RawRecord]) -> list[dict[str, Any]]:
    return [filter_payload(ALLOWLISTS[r.entity], dict(r.payload)) for r in records]


@pytest.mark.req("REQ-006")
async def test_req006_satisfies_the_connector_contract(router: respx.MockRouter) -> None:
    conn, _ = build(router)
    assert isinstance(conn, Connector)
    assert conn.describe().source == "hubspot"


@pytest.mark.req("REQ-006")
async def test_req006_backfill_stores_owners_companies_deals_and_links(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router)
    records = await collect(conn)
    by_entity: dict[str, list[RawRecord]] = {}
    for r in records:
        by_entity.setdefault(r.entity, []).append(r)
    assert stored(by_entity["owner"]) == [
        {"name": "Synthetic Owner", "email": "owner@example.test", "archived": False}
    ]
    assert stored(by_entity["company"])[0] == {
        "name": "Synthetic Co",
        "domain": "synthetic.example.test",
        "industry": "SOFTWARE",
        "updated": STAMP,
    }
    first_deal = stored(by_entity["deal"])[0]
    assert first_deal == {
        "name": "Synthetic Deal",
        "pipeline": "default",
        "stage": "proposal",
        "amount": "12000.50",
        "close_date": "2026-12-15T00:00:00.000Z",
        "owner_id": "501",
        "is_closed": "false",
        "is_closed_won": "false",
        "updated": STAMP,
    }
    assert [(r.source_id, dict(r.payload)) for r in by_entity["deal_company"]] == [
        ("21-11", {"deal_id": "21", "company_id": "11"})
    ]
    assert {r.source_id for r in by_entity["deal"]} == {"21", "22"}
    assert [
        (r.source_id, s)
        for r, s in zip(
            by_entity["pipeline_stage"], stored(by_entity["pipeline_stage"]), strict=True
        )
    ] == [
        (
            "default:proposal",
            {
                "pipeline_id": "default",
                "pipeline_label": "Sales Pipeline",
                "pipeline_position": 0,
                "stage_id": "proposal",
                "label": "Proposal sent",
                "position": 1,
            },
        ),
        (
            "default:closedwon",
            {
                "pipeline_id": "default",
                "pipeline_label": "Sales Pipeline",
                "pipeline_position": 0,
                "stage_id": "closedwon",
                "label": "Closed won",
                "position": 2,
            },
        ),
    ]


@pytest.mark.req("REQ-006")
@pytest.mark.req("REQ-077")
async def test_req006_contacts_notes_emails_are_not_stored(router: respx.MockRouter) -> None:
    conn, recorder = build(router)
    dumped = json.dumps(stored(await collect(conn)) + stored(await collect(conn, "incremental")))
    for text in ("contact@example.test", "+00 111", "private note", "private subject", "free text"):
        assert text not in dumped
    assert "+00 000 0000" not in dumped
    paths = {c.url.path for c in recorder.calls}
    assert not any(
        seg in p for p in paths for seg in ("contacts", "notes", "emails", "engagements")
    )


@pytest.mark.req("REQ-006")
async def test_req006_only_read_calls_are_sent(router: respx.MockRouter) -> None:
    conn, recorder = build(router)
    await collect(conn)
    await collect(conn, "incremental")
    assert {c.method for c in recorder.calls} == {"GET", "POST"}
    assert {c.url.path for c in recorder.calls if c.method == "POST"} <= POST_ALLOWLIST


@pytest.mark.req("REQ-006")
async def test_req006_incremental_searches_since_and_reads_links(router: respx.MockRouter) -> None:
    conn, recorder = build(router)
    since = NOW - timedelta(hours=3)
    records = [r async for p in conn.incremental(None, since) for r in p.records]
    search = next(c for c in recorder.calls if c.url.path.endswith("/deals/search"))
    filt = json.loads(search.content)["filterGroups"][0]["filters"][0]
    assert filt["value"] == str(int(since.timestamp() * 1000))
    assert [r.source_id for r in records if r.entity == "deal_company"] == ["21-11"]


@pytest.mark.req("REQ-006")
async def test_req006_cursor_resumes_at_the_stage_and_token(router: respx.MockRouter) -> None:
    conn, recorder = build(router)
    pages = [p async for p in conn.backfill("deals:p2")]
    assert [r.source_id for r in pages[0].records if r.entity == "deal"] == ["22"]
    assert pages[-1].next_cursor is None
    assert {c.url.path for c in recorder.calls} == {"/crm/v3/objects/deals"}


@pytest.mark.req("REQ-006")
async def test_req006_page_cursors_chain_across_stages(router: respx.MockRouter) -> None:
    conn, _ = build(router)
    cursors = [p.next_cursor async for p in conn.backfill(None)]
    assert cursors == ["owners:", "companies:", "deals:", "deals:p2", None]


@pytest.mark.req("REQ-006")
async def test_req006_archived_rows_are_skipped_and_reconcile_lists_ids(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router)
    assert await conn.reconcile() == {
        "owner": frozenset({"501"}),
        "company": frozenset({"11"}),
        "deal": frozenset({"21", "22"}),
        "deal_company": frozenset({"21-11"}),
        "pipeline_stage": frozenset({"default:proposal", "default:closedwon"}),
    }
    assert await conn._records("deals", {"id": "9", "archived": True}) == []
    assert await conn._records("deals", {"id": "../9"}) == []


@pytest.mark.req("REQ-006")
async def test_req006_naive_since_fails_fast_and_unknown_live_kind_raises(
    router: respx.MockRouter,
) -> None:
    conn, _ = build(router)
    with pytest.raises(ValueError):
        conn.incremental(None, datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="unsupported"):
        await conn.live_lookup("deal", "1")


def build_with(router: respx.MockRouter, responder: Any) -> tuple[HubSpotConnector, CallRecorder]:
    recorder = CallRecorder(responder, allowed_posts=POST_ALLOWLIST)
    recorder.install(router)
    client = SourceClient(
        "hubspot",
        BASE,
        RequestBudget(limit=10_000, window_seconds=60),
        post_allowlist=POST_ALLOWLIST,
    )
    return HubSpotConnector(client, clock=lambda: NOW), recorder


@pytest.mark.req("REQ-006")
async def test_req006_incremental_search_pages_by_id_past_the_10000_limit(
    router: respx.MockRouter,
) -> None:
    total = 250

    def respond_search(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/crm/v3/objects/companies/search":
            return page([])
        body = json.loads(request.content)
        if "after" in body:  # the real API fails an offset of 10,000 or more
            return httpx.Response(400)
        last = int(
            next(f for f in body["filterGroups"][0]["filters"] if f["operator"] == "GT")["value"]
        )
        ids = range(last + 1, min(last + 100, total) + 1)
        return page([{**COMPANY, "id": str(i)} for i in ids], after="x")

    conn, _ = build_with(router, respond_search)
    pages = [p async for p in conn.incremental(None, NOW - timedelta(days=1))]
    companies = [r.source_id for p in pages for r in p.records if r.entity == "company"]
    assert companies == [str(i) for i in range(1, total + 1)]
    assert [p.next_cursor for p in pages][:5] == [
        "owners:",
        "companies:",
        "companies:100",
        "companies:200",
        "deals:",
    ]
    resumed = [p async for p in conn.incremental("companies:200", NOW - timedelta(days=1))]
    first = [r.source_id for r in resumed[0].records if r.entity == "company"]
    assert first[0] == "201"


@pytest.mark.req("REQ-006")
async def test_req006_list_deal_without_associations_key_makes_no_v4_call(
    router: respx.MockRouter,
) -> None:
    bare = {k: v for k, v in DEAL.items() if k != "associations"}

    def respond_list(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/crm/v3/objects/deals":
            return page([bare])
        return page([])

    conn, recorder = build_with(router, respond_list)
    records = await collect(conn)
    assert [r.entity for r in records] == ["deal"]
    assert not any("/crm/v4/" in c.url.path for c in recorder.calls)


@pytest.mark.req("REQ-006")
async def test_req006_v4_associations_page_and_tolerate_404(router: respx.MockRouter) -> None:
    def respond_v4(request: httpx.Request) -> httpx.Response:
        if "/deals/21/" in request.url.path:
            if "after" not in request.url.params:
                return page([{"toObjectId": 11}], after="n2")
            return page([{"toObjectId": 12}])
        return httpx.Response(404)

    conn, _ = build_with(router, respond_v4)
    assert await conn._deal_companies("21", {}, listed=False) == ["11", "12"]
    assert await conn._deal_companies("99", {}, listed=False) == []


@pytest.mark.req("REQ-039")
async def test_req039_live_lookup_skips_a_linked_object_that_is_gone(
    router: respx.MockRouter,
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/crm/v4/objects/contacts/9/associations/"):
            links = [{"toObjectId": 1}, {"toObjectId": 2}] if path.endswith("/notes") else []
            return page(links)
        if path == "/crm/v3/objects/notes/1":
            return httpx.Response(404)
        return httpx.Response(200, json={"properties": {"hs_note_body": "SYN-NOTE"}})

    conn, _ = build_with(router, respond)
    result = await conn.live_lookup("notes", "9")
    assert [i["hs_note_body"] for i in result["notes"]] == ["SYN-NOTE"]


@pytest.mark.req("REQ-039")
async def test_req039_live_lookup_caps_links_and_ignores_non_numeric_ids(
    router: respx.MockRouter,
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/crm/v4/objects/contacts/9/associations/"):
            if not path.endswith("/notes"):
                return page([])
            ids: list[Any] = [1, "../x", *range(2, 12)]
            return page([{"toObjectId": n} for n in ids])
        return httpx.Response(200, json={"properties": {"hs_note_body": "SYN-NOTE"}})

    conn, recorder = build_with(router, respond)
    await conn.live_lookup("notes", "9")
    item_gets = [c for c in recorder.calls if c.url.path.startswith("/crm/v3/objects/notes/")]
    assert len(item_gets) <= 10
    assert all(c.url.path.rsplit("/", 1)[1].isdigit() for c in item_gets)
    assert not any("x" in c.url.path.rsplit("/", 1)[1] for c in item_gets)


@pytest.mark.req("REQ-006")
async def test_req006_a_refused_pipelines_read_does_not_stop_the_run(
    router: respx.MockRouter,
) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/crm/v3/pipelines/deals":
            return httpx.Response(403, json={"category": "MISSING_SCOPES"})
        return respond(request)

    conn, _ = build_with(router, refuse)
    entities = {r.entity for r in await collect(conn)}
    assert entities == {"owner", "company", "deal", "deal_company"}
    # A refused list is not an empty list: the reconcile must not take the stages as deleted.
    listed = await conn.reconcile()
    assert "pipeline_stage" not in listed
    assert listed["deal"] == frozenset({"21", "22"})


@pytest.mark.req("REQ-006")
async def test_req006_a_failed_pipelines_read_fails_the_run(router: respx.MockRouter) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/crm/v3/pipelines/deals":
            return httpx.Response(500)
        return respond(request)

    conn, _ = build_with(router, fail)
    with pytest.raises(httpx.HTTPStatusError):
        await collect(conn)


@pytest.mark.req("REQ-006")
async def test_req006_an_incremental_run_reads_the_pipelines_in_full(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router)
    records = await collect(conn, "incremental")
    assert [r.source_id for r in records if r.entity == "pipeline_stage"] == [
        "default:proposal",
        "default:closedwon",
    ]
    assert "/crm/v3/pipelines/deals" in {c.url.path for c in recorder.calls}


@pytest.mark.req("REQ-090")
async def test_req090_the_access_test_does_not_read_the_pipelines(
    router: respx.MockRouter,
) -> None:
    conn, recorder = build(router)
    await conn.check_access()
    assert {c.url.path for c in recorder.calls} == {
        "/crm/v3/owners",
        "/crm/v3/objects/companies",
        "/crm/v3/objects/deals",
    }


_BARE = {
    "pipeline_id": "p",
    "pipeline_label": None,
    "pipeline_position": None,
    "stage_id": "",
    "label": None,
    "position": None,
}


@pytest.mark.req("REQ-077")
def test_req077_a_pipeline_gives_names_and_order_only_and_skips_bad_rows() -> None:
    assert list(pipeline_stages({**PIPELINE, "archived": True})) == []
    assert list(pipeline_stages({"id": 7, "stages": PIPELINE["stages"]})) == []
    assert list(pipeline_stages({"id": "p", "stages": "none"})) == []
    odd = {
        "id": "p",
        "label": "  ",
        "displayOrder": True,
        "stages": [
            "text",
            {"id": 5},
            {"id": "s", "label": 3, "displayOrder": "2", "extra": "x"},
            {"id": "big", "label": "Big", "displayOrder": 1000},
            {"id": "neg", "label": "Neg", "displayOrder": -1},
            {"id": "max", "label": "Max", "displayOrder": 999},
        ],
    }
    assert list(pipeline_stages(odd)) == [
        (
            "p:s",
            {
                "pipeline_id": "p",
                "pipeline_label": None,
                "pipeline_position": None,
                "stage_id": "s",
                "label": None,
                "position": None,
            },
        ),
        # A display order outside 0 to 999 gives no position.
        ("p:big", {**_BARE, "stage_id": "big", "label": "Big"}),
        ("p:neg", {**_BARE, "stage_id": "neg", "label": "Neg"}),
        ("p:max", {**_BARE, "stage_id": "max", "label": "Max", "position": 999}),
    ]
