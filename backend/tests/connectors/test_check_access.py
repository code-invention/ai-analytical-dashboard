"""check_access() sends one smallest read per entity type of each source (REQ-090, REQ-067)."""

import pytest
import respx

from aiad.connectors.hubspot.connector import HubSpotConnector
from aiad.connectors.jira.connector import JiraConnector
from aiad.connectors.moco.connector import MocoConnector
from aiad.sync.access_check import AccessCheck
from aiad.sync.budget import RequestBudget
from aiad.sync.http import SourceClient
from connectors.moco.conftest import BASE, TODAY

JIRA = "https://acme.atlassian.net"
HUBSPOT = "https://api.hubapi.com"


def _client(source: str, base: str) -> SourceClient:
    return SourceClient(source, base, RequestBudget(limit=1000, window_seconds=60))


@pytest.mark.req("REQ-090")
async def test_req090_moco_key_that_reads_users_but_not_time_entries() -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.get("/api/v1/users").respond(200, json=[])
        router.get("/api/v1/schedules").respond(200, json=[])
        router.get("/api/v1/activities").respond(403, json={"message": "SYN-DETAIL"})
        moco = MocoConnector(_client("moco", BASE), today=lambda: TODAY)
        check = await moco.check_access()
        sent = [call.request for call in router.calls]
    assert (check.failure_class, check.entity) == ("permission_missing", "time entries")
    assert check.readable == ("users", "absences")
    assert {r.method for r in sent} == {"GET"}
    assert all(r.url.params["per_page"] == "1" for r in sent)


@pytest.mark.req("REQ-090")
async def test_req090_moco_checks_only_the_areas_that_are_on() -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.get("/api/v1/users").respond(200, json=[])
        router.get("/api/v1/schedules").respond(200, json=[])
        router.get("/api/v1/activities").respond(200, json=[])
        check = await MocoConnector(_client("moco", BASE), today=lambda: TODAY).check_access()
        calls = len(router.calls)
    assert check.readable == ("users", "absences", "time entries")
    assert calls == 3


@pytest.mark.req("REQ-090")
async def test_req090_jira_reads_projects_and_issues_with_one_record_each() -> None:
    with respx.mock(base_url=JIRA, assert_all_called=False) as router:
        router.get("/rest/api/3/project/search").respond(200, json={"values": [{"key": "ABC"}]})
        router.get("/rest/api/3/search/jql").respond(403, json={})
        check = await JiraConnector(_client("jira", JIRA), projects=[]).check_access()
    assert (check.failure_class, check.entity, check.readable) == (
        "permission_missing",
        "issues",
        ("projects",),
    )


@pytest.mark.req("REQ-090")
async def test_req090_hubspot_reads_owners_companies_and_deals() -> None:
    with respx.mock(base_url=HUBSPOT, assert_all_called=False) as router:
        for path in ("owners", "objects/companies", "objects/deals"):
            router.get(f"/crm/v3/{path}").respond(200, json={"results": []})
        check = await HubSpotConnector(_client("hubspot", HUBSPOT)).check_access()
        assert check.readable == ("owners", "companies", "deals")
        assert all(c.request.url.params["limit"] == "1" for c in router.calls)


@pytest.mark.req("REQ-090")
async def test_req090_an_unknown_base_address_answers_address_not_found() -> None:
    with respx.mock(base_url=JIRA, assert_all_called=False) as router:
        router.get("/rest/api/3/project/search").respond(404)
        check = await JiraConnector(_client("jira", JIRA), projects=[]).check_access()
    assert (check.failure_class, check.entity) == ("address_not_found", None)


@pytest.mark.req("REQ-004")
async def test_req004_the_jira_issue_probe_reads_one_project_and_never_tal() -> None:
    with respx.mock(base_url=JIRA, assert_all_called=False) as router:
        values = [{"key": "TAL"}, {"key": "ABC"}]
        router.get("/rest/api/3/project/search").respond(200, json={"values": values})
        router.get("/rest/api/3/search/jql").respond(200, json={"issues": []})
        check = await JiraConnector(_client("jira", JIRA), projects=[]).check_access()
        params = router.calls[-1].request.url.params
    assert check.ok
    assert params["jql"].startswith('project = "ABC"')
    assert "TAL" not in params["jql"]
    assert params["maxResults"] == "1"


@pytest.mark.req("REQ-004")
async def test_req004_with_only_tal_the_issues_are_not_tested() -> None:
    with respx.mock(base_url=JIRA, assert_all_called=False) as router:
        router.get("/rest/api/3/project/search").respond(200, json={"values": [{"key": "TAL"}]})
        check = await JiraConnector(_client("jira", JIRA), projects=[]).check_access()
        paths = [c.request.url.path for c in router.calls]
    assert check == AccessCheck(True, None, None, ("projects",))
    assert paths == ["/rest/api/3/project/search"]


@pytest.mark.req("REQ-090")
async def test_req090_a_400_on_the_issue_search_is_not_a_missing_permission() -> None:
    with respx.mock(base_url=JIRA, assert_all_called=False) as router:
        router.get("/rest/api/3/project/search").respond(200, json={"values": [{"key": "ABC"}]})
        router.get("/rest/api/3/search/jql").respond(400, json={})
        check = await JiraConnector(_client("jira", JIRA), projects=[]).check_access()
    assert (check.failure_class, check.entity) == ("unreachable", None)
    assert check.readable == ("projects",)
