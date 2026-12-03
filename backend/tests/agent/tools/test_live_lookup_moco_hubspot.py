"""MOCO and HubSpot live lookup tools: real connectors, synthetic payloads, GET-only recorder."""

import inspect
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import respx
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent.test_graph import model
from agent.tools.test_live_lookup import data_row_counts, lookup_call, stored_text
from aiad.agent.graph import ask, build_graph
from aiad.agent.tools.live_lookup import (
    HUBSPOT_TOOL,
    MOCO_TOOL,
    REMOVED,
    UNAVAILABLE,
    build_moco_hubspot_tools,
)
from aiad.connectors.hubspot.connector import POST_ALLOWLIST, HubSpotConnector
from aiad.connectors.moco.areas import DEFAULT_ENTITIES
from aiad.connectors.moco.connector import MocoConnector
from aiad.sync.budget import RequestBudget
from aiad.sync.http import SourceClient
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.recorder import CallRecorder

MOCO_BASE = "https://acme.mocoapp.com"
HUBSPOT_BASE = "https://api.hubapi.com"
CONTACT = {
    "id": 77,
    "firstname": "Ada",
    "lastname": "Synthetic",
    "job_position": "SYN-POSITION",
    "company": {"id": 5, "name": "SYN-COMPANY"},
    "work_email": "ada@synthetic.example.test",
    "work_phone": "+00 111",
    "home_address": "SYN-HOME-ADDRESS",
    "birthday": "1900-03-03",
    "mobile_phone": "SYN-MOBILE",
}
NEVER_RETURN = ("SYN-HOME-ADDRESS", "1900-03-03", "SYN-MOBILE")


def moco_respond(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/v1/contacts/people/77":
        return httpx.Response(200, json=CONTACT)
    if path == "/api/v1/activities/3001":
        return httpx.Response(200, json={"id": 3001, "description": "SYN-DESCRIPTION"})
    return httpx.Response(404)


def hubspot_respond(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/crm/v3/objects/contacts/9":
        props = {"firstname": "Bo", "lastname": "Synthetic", "email": "bo@synthetic.example.test"}
        return httpx.Response(200, json={"id": "9", "properties": props})
    if path.startswith("/crm/v4/objects/contacts/9/associations/"):
        kind = path.rsplit("/", 1)[1]
        links = {"notes": [4], "emails": [5], "meetings": [6], "calls": []}[kind]
        return httpx.Response(200, json={"results": [{"toObjectId": n} for n in links]})
    texts = {
        "/crm/v3/objects/notes/4": {"hs_note_body": "SYN-NOTE"},
        "/crm/v3/objects/emails/5": {"hs_email_subject": "SYN-SUBJECT"},
        "/crm/v3/objects/meetings/6": {"hs_meeting_title": "SYN-MEETING"},
    }
    if path in texts:
        return httpx.Response(200, json={"id": "1", "properties": texts[path]})
    return httpx.Response(404)


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False) as router:
        yield router


def sources(
    router: respx.MockRouter,
) -> tuple[MocoConnector, HubSpotConnector, CallRecorder, CallRecorder]:
    moco_calls, hub_calls = CallRecorder(moco_respond), CallRecorder(hubspot_respond)
    router.route(host="acme.mocoapp.com").mock(side_effect=moco_calls)
    router.route(host="api.hubapi.com").mock(side_effect=hub_calls)
    budget = RequestBudget(limit=10_000, window_seconds=60)
    moco = MocoConnector(SourceClient("moco", MOCO_BASE, budget), areas=DEFAULT_ENTITIES)
    hub_client = SourceClient("hubspot", HUBSPOT_BASE, budget, post_allowlist=POST_ALLOWLIST)
    return moco, HubSpotConnector(hub_client), moco_calls, hub_calls


def body(out: str) -> dict[str, Any]:
    parsed: dict[str, Any] = json.loads(out.split("\n", 1)[1].rsplit("\n", 1)[0])
    return parsed


@pytest.mark.req("REQ-039")
async def test_req039_moco_contact_returns_only_the_answer_fields(
    router: respx.MockRouter,
) -> None:
    moco, hub, moco_calls, _ = sources(router)
    tool, _ = build_moco_hubspot_tools(moco, hub)
    out = await tool.ainvoke({"kind": "contact", "ref": "77"})
    assert out.startswith('<data source="moco" kind="contact" ref="77">')
    assert body(out) == {
        "name": "Ada Synthetic",
        "position": "SYN-POSITION",
        "company": "SYN-COMPANY",
        "work_email": "ada@synthetic.example.test",
        "work_phone": "+00 111",
    }
    assert [x for x in NEVER_RETURN if x in out] == []
    assert [(c.method, c.url.path) for c in moco_calls.calls] == [
        ("GET", "/api/v1/contacts/people/77")
    ]


@pytest.mark.req("REQ-039")
async def test_req039_moco_description_lookup_still_works(router: respx.MockRouter) -> None:
    moco, hub, _, _ = sources(router)
    tool, _ = build_moco_hubspot_tools(moco, hub)
    out = await tool.ainvoke({"kind": "time_entry_description", "ref": "3001"})
    assert body(out) == {"description": "SYN-DESCRIPTION"}


@pytest.mark.req("REQ-039")
@pytest.mark.parametrize(
    ("kind", "ref"),
    [("user", "77"), ("contact", "../users"), ("contact", "٧٧"), ("contact", "")],
)
async def test_req039_moco_unsupported_kind_or_ref_raises_and_sends_nothing(
    router: respx.MockRouter, kind: str, ref: str
) -> None:
    moco, _, moco_calls, _ = sources(router)
    with pytest.raises(ValueError, match="unsupported"):
        await moco.live_lookup(kind, ref)
    assert moco_calls.calls == []


@pytest.mark.req("REQ-039")
async def test_req039_moco_tool_gives_a_plain_message_on_unsupported_input(
    router: respx.MockRouter,
) -> None:
    moco, hub, moco_calls, _ = sources(router)
    tool, _ = build_moco_hubspot_tools(moco, hub)
    out = await tool.ainvoke({"kind": "contact", "ref": "abc"})
    assert out == UNAVAILABLE
    assert moco_calls.calls == []


@pytest.mark.req("REQ-039")
async def test_req039_hubspot_contact_returns_the_contact_properties(
    router: respx.MockRouter,
) -> None:
    moco, hub, _, hub_calls = sources(router)
    _, tool = build_moco_hubspot_tools(moco, hub)
    out = await tool.ainvoke({"kind": "contact", "contact_id": "9"})
    assert out.startswith('<data source="hubspot" kind="contact" ref="9">')
    assert body(out)["email"] == "bo@synthetic.example.test"
    assert {c.method for c in hub_calls.calls} == {"GET"}


@pytest.mark.req("REQ-039")
@pytest.mark.parametrize(
    ("kind", "marker"),
    [("notes", "SYN-NOTE"), ("emails", "SYN-SUBJECT"), ("activity", "SYN-MEETING")],
)
async def test_req039_hubspot_linked_detail_is_read_with_get_only(
    router: respx.MockRouter, kind: str, marker: str
) -> None:
    moco, hub, _, hub_calls = sources(router)
    _, tool = build_moco_hubspot_tools(moco, hub)
    out = await tool.ainvoke({"kind": kind, "contact_id": "9"})
    assert marker in out
    assert hub_calls.calls
    assert {c.method for c in hub_calls.calls} == {"GET"}


@pytest.mark.req("REQ-039")
async def test_req039_hubspot_unknown_association_gives_an_empty_list(
    router: respx.MockRouter,
) -> None:
    _, hub, _, _ = sources(router)
    assert await hub.live_lookup("notes", "12") == {"notes": []}


@pytest.mark.req("REQ-039")
@pytest.mark.parametrize(("kind", "ref"), [("deal", "9"), ("notes", "9/../1"), ("contact", "x")])
async def test_req039_hubspot_unsupported_kind_or_ref_raises_and_sends_nothing(
    router: respx.MockRouter, kind: str, ref: str
) -> None:
    _, hub, _, hub_calls = sources(router)
    with pytest.raises(ValueError, match="unsupported"):
        await hub.live_lookup(kind, ref)
    assert hub_calls.calls == []


@pytest.mark.req("REQ-039")
async def test_req039_results_reach_the_model_but_not_the_saved_state(
    router: respx.MockRouter,
) -> None:
    moco, hub, moco_calls, _ = sources(router)
    tools = build_moco_hubspot_tools(moco, hub)
    m = model(
        lookup_call(MOCO_TOOL, {"kind": "contact", "ref": "77"}),
        AIMessage("Ada is SYN-POSITION."),
    )
    saver = InMemorySaver()
    graph = build_graph(m, tools, saver)
    assert await ask(graph, "Who is contact 77?", "t1") == "Ada is SYN-POSITION."
    seen = [x for x in m.seen[1] if isinstance(x, ToolMessage)]
    assert "SYN-COMPANY" in str(seen[0].content)
    stored = await stored_text(saver, "t1")
    assert "SYN-COMPANY" not in stored
    assert "<data" not in stored
    state = (await graph.aget_state({"configurable": {"thread_id": "t1"}})).values["messages"]
    assert [x.content for x in state if isinstance(x, ToolMessage)] == [REMOVED]
    assert [(c.method, c.url.path) for c in moco_calls.calls] == [
        ("GET", "/api/v1/contacts/people/77")
    ]


@pytest.mark.req("REQ-039")
async def test_req039_hubspot_tool_result_is_hidden_after_the_turn(
    router: respx.MockRouter,
) -> None:
    moco, hub, _, _ = sources(router)
    m = model(
        lookup_call(HUBSPOT_TOOL, {"kind": "notes", "contact_id": "9"}),
        AIMessage("There is one note."),
    )
    saver = InMemorySaver()
    graph = build_graph(m, build_moco_hubspot_tools(moco, hub), saver)
    await ask(graph, "Notes of contact 9?", "t2")
    assert "SYN-NOTE" in str(m.seen[1])
    assert "SYN-NOTE" not in await stored_text(saver, "t2")


@pytest.mark.integration
@pytest.mark.req("REQ-039")
async def test_req039_lookups_store_nothing_in_raw_core_or_curated(
    router: respx.MockRouter,
    migrated_url: str,  # noqa: F811
) -> None:
    admin = migrated_url.replace("+psycopg", "")
    moco, hub, _, _ = sources(router)
    before = await data_row_counts(admin)
    await moco.live_lookup("contact", "77")
    await moco.live_lookup("time_entry_description", "3001")
    for kind in ("contact", "notes", "emails", "activity"):
        await hub.live_lookup(kind, "9")
    assert await data_row_counts(admin) == before


@pytest.mark.req("REQ-039")
def test_req039_tools_take_no_database_handle() -> None:
    params = inspect.signature(build_moco_hubspot_tools).parameters
    assert list(params) == ["moco", "hubspot"]
