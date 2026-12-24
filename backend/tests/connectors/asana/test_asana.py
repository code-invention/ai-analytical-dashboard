"""Asana connector tests on synthetic payloads; the recorder fails on any write call."""

from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest
import respx

from aiad.admin.access_messages import message_for
from aiad.connectors.asana import mapping
from aiad.connectors.asana.connector import AsanaConnector
from aiad.sync.access_check import AccessCheck
from aiad.sync.budget import RequestBudget
from aiad.sync.contract import Connector
from aiad.sync.http import ForbiddenMethodError, SourceClient
from sync.recorder import CallRecorder

BASE = "https://app.asana.com"
SELECTED = "1001"
OTHER = "1002"
WORKSPACE_NAME = "SYN-WORKSPACE-NAME-495"
TASK = {
    "gid": "5001",
    "name": "SYN-TASK-NAME-495",
    "notes": "SYN-NOTES-495",
    "assignee": {"gid": "7001", "name": "SYN-PERSON-495", "email": "person@example.test"},
    "resource_subtype": "default_task",
    "completed": True,
    "completed_at": "2026-11-02T10:00:00.000Z",
    "created_at": "2026-10-01T09:00:00.000Z",
    "modified_at": "2026-11-02T10:00:00.000Z",
    "due_on": "2026-11-01",
    "custom_fields": [{"gid": "9", "display_value": "SYN-CUSTOM-495"}],
    "projects": [{"gid": SELECTED}, {"gid": OTHER, "name": "SYN-OTHER-PROJECT"}],
    "memberships": [
        {"project": {"gid": SELECTED}, "section": {"name": "SYN-SECTION-527"}},
        {"project": {"gid": OTHER, "name": "SYN-OTHER-PROJECT"}, "section": {"name": "Hidden"}},
    ],
}


def _client() -> SourceClient:
    return SourceClient("asana", BASE, RequestBudget(limit=1000, window_seconds=60))


def _connector(**kwargs: object) -> AsanaConnector:
    return AsanaConnector(_client(), **kwargs)  # type: ignore[arg-type]


def _respond(
    statuses: dict[str, int] | None = None, projects: list[dict[str, str]] | None = None
) -> Callable[[httpx.Request], httpx.Response]:
    statuses = statuses or {}
    bodies = {
        "/api/1.0/workspaces": [{"gid": "11", "name": WORKSPACE_NAME}],
        "/api/1.0/projects": [{"gid": SELECTED}] if projects is None else projects,
        "/api/1.0/tasks": [{"gid": "5001", "name": "SYN-TASK-NAME-495"}],
    }

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        return httpx.Response(statuses.get(path, 200), json={"data": bodies[path]})

    return respond


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-001")
def test_req098_describe_lists_project_and_task_with_the_allow_list() -> None:
    description = _connector().describe()
    assert isinstance(_connector(), Connector)
    assert description.source == "asana"
    assert description.entities == {
        "project": {"name", "archived", "start_on", "due_on", "created_at", "modified_at"},
        "task": {
            "project_gids", "resource_subtype", "completed", "completed_at", "created_at",
            "modified_at", "due_on",
        },
    }  # fmt: skip


@pytest.mark.req("REQ-077")
def test_req077_task_mapping_keeps_the_allow_list_and_the_selected_projects_only() -> None:
    fields = mapping.map_task(TASK, {SELECTED})
    assert set(fields) == mapping.TASK_FIELDS
    assert fields["project_gids"] == [SELECTED]
    dumped = repr(fields)
    # AIAD-540: the assignee is not kept, also when Asana sends one.
    for never in (
        "SYN-TASK-NAME", "SYN-NOTES", "SYN-PERSON", "example.test", "SYN-CUSTOM", OTHER,
        "SYN-SECTION", "SYN-OTHER-PROJECT", "7001", "assignee",
    ):  # fmt: skip
        assert never not in dumped


@pytest.mark.req("REQ-098")
def test_req098_task_projects_come_from_the_projects_field_not_from_memberships() -> None:
    # AIAD-527: a section in a membership needs a scope that Asana does not give to OAuth apps.
    assert "projects.gid" in mapping.TASK_OPT_FIELDS
    assert not [f for f in mapping.TASK_OPT_FIELDS if f.startswith("memberships")]
    only_memberships = {k: v for k, v in TASK.items() if k != "projects"}
    assert mapping.map_task(only_memberships, {SELECTED})["project_gids"] == []
    twice = {**TASK, "projects": [{"gid": SELECTED}, {"gid": SELECTED}, "bad", {"name": "x"}]}
    assert mapping.map_task(twice, {SELECTED})["project_gids"] == [SELECTED]


@pytest.mark.req("REQ-098")
def test_req098_the_task_request_names_no_field_of_a_user() -> None:
    # AIAD-540: Asana refuses `assignee.gid` with a 403 without the scope `users:read`, and
    # the sign-in asks for no user scope. Every field of a user is behind that scope.
    for field in mapping.TASK_OPT_FIELDS + mapping.PROJECT_OPT_FIELDS:
        assert field.split(".")[0] not in (
            "assignee", "assignee_section", "completed_by", "created_by", "followers",
            "owner", "members", "hearts", "likes",
        )  # fmt: skip
    assert mapping.TASK_OPT_FIELDS == (
        "gid", "resource_subtype", "completed", "completed_at", "created_at", "modified_at",
        "due_on", "projects.gid",
    )  # fmt: skip


@pytest.mark.req("REQ-077")
def test_req077_project_mapping_drops_notes_and_members() -> None:
    raw = {"gid": "1", "name": "Syn", "archived": False, "notes": "SYN-NOTES", "members": [1]}
    fields = mapping.map_project(raw)
    assert set(fields) == mapping.PROJECT_FIELDS
    assert "SYN-NOTES" not in repr(fields)


@pytest.mark.req("REQ-077")
def test_req077_the_opt_fields_name_no_field_outside_the_allow_list() -> None:
    wanted = " ".join((*mapping.TASK_OPT_FIELDS, *mapping.PROJECT_OPT_FIELDS))
    for banned in (
        "notes", "custom_fields", "assignee", "name,", "memberships", "section",
    ):  # fmt: skip
        assert banned not in f"{wanted},"


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-090")
async def test_req090_a_pass_calls_workspaces_and_no_user_endpoint() -> None:
    recorder = CallRecorder(_respond())
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        recorder.install(router)
        check = await _connector().check_access()
    assert check == AccessCheck(True, None, None, ("projects", "tasks"))
    assert message_for("asana", check) == (
        "Asana accepted the token. AIAD can read projects and tasks."
    )
    paths = [call.url.path for call in recorder.calls]
    assert paths[0] == "/api/1.0/workspaces"
    assert not [p for p in paths if "/users" in p]
    assert all(
        c.url.host == "app.asana.com" and "opt_fields" in c.url.params for c in recorder.calls
    )
    # AIAD-527: the test reads the project and the task with the fields of the sync.
    fields = {c.url.path: c.url.params["opt_fields"] for c in recorder.calls}
    assert fields == {
        "/api/1.0/workspaces": "gid",
        "/api/1.0/projects": ",".join(mapping.PROJECT_OPT_FIELDS),
        "/api/1.0/tasks": ",".join(mapping.TASK_OPT_FIELDS),
    }


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize(
    ("status", "failure"),
    [(401, "access_rejected"), (403, "permission_missing"), (429, "rate_limited")],
)
async def test_req090_a_failed_workspace_read_gives_its_failure_class(
    status: int, failure: str
) -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(return_value=httpx.Response(status, headers={"retry-after": "0"}))
        check = await _connector().check_access()
    assert check.failure_class == failure
    assert not check.ok


@pytest.mark.req("REQ-090")
async def test_req090_a_network_error_gives_unreachable() -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(side_effect=httpx.ConnectError("boom"))
        check = await _connector().check_access()
    assert check.failure_class == "unreachable"


@pytest.mark.req("REQ-090")
async def test_req090_missing_task_permission_names_tasks() -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(side_effect=_respond({"/api/1.0/tasks": 403}))
        check = await _connector().check_access()
    assert (check.failure_class, check.entity, check.readable) == (
        "permission_missing",
        "tasks",
        ("projects",),
    )


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-098")
async def test_req090_a_refused_task_read_names_the_permission_that_asana_asks_for() -> None:
    # AIAD-539: the form of Asana's answer for a missing scope, with a synthetic help address.
    refusal = {
        "errors": [
            {
                "message": "The following scopes must be present to fulfill this request: "
                "users:read",
                "help": "https://asana.test/help/SYN-HELP-539",
            }
        ]
    }

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/1.0/tasks":
            return httpx.Response(403, json=refusal)
        return _respond()(request)

    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(side_effect=respond)
        check = await _connector(projects=[SELECTED]).check_access()
    assert check == AccessCheck(
        False, "permission_missing", "tasks", ("projects",), ("users:read",)
    )
    message = message_for("asana", check)
    assert message == (
        "The token works, but it cannot read tasks. "
        "Asana asks for the permission users:read. Contact IT Operations."
    )
    assert "SYN-HELP" not in repr(check) + message


@pytest.mark.req("REQ-098")
@pytest.mark.req("REQ-090")
async def test_req098_the_test_sends_the_task_request_of_the_first_import() -> None:
    # AIAD-539: a request that Asana refuses in the first import must fail the test also.
    def respond(request: httpx.Request) -> httpx.Response:
        one = request.url.path == f"/api/1.0/projects/{SELECTED}"
        return httpx.Response(200, json={"data": {"gid": SELECTED} if one else [{"gid": "11"}]})

    def task_request(recorder: CallRecorder) -> dict[str, str]:
        (call,) = [c for c in recorder.calls if c.url.path == "/api/1.0/tasks"]
        return dict(call.url.params)

    now = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    tested, imported = CallRecorder(respond), CallRecorder(respond)
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        tested.install(router)
        check = await _connector(projects=[SELECTED], clock=lambda: now).check_access()
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        imported.install(router)
        pages = [p async for p in _connector(projects=[SELECTED], clock=lambda: now).backfill(None)]
    assert check.ok
    assert len(pages) == 1
    assert task_request(tested) == {**task_request(imported), "limit": "1"}
    assert task_request(tested)["completed_since"] == "2024-12-24T10:00:00Z"


@pytest.mark.req("REQ-090")
async def test_req090_a_workspace_without_a_project_passes() -> None:
    recorder = CallRecorder(_respond(projects=[]))
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        recorder.install(router)
        check = await _connector().check_access()
    assert check.ok
    assert [c.url.path for c in recorder.calls] == ["/api/1.0/workspaces", "/api/1.0/projects"]


@pytest.mark.req("REQ-070")
@pytest.mark.req("REQ-077")
async def test_req077_no_workspace_name_reaches_the_result_or_the_logs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        router.route().mock(side_effect=_respond())
        check = await _connector().check_access()
    out = capsys.readouterr()
    assert WORKSPACE_NAME not in repr(check) + message_for("asana", check) + out.out + out.err


@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-067")
async def test_req067_a_write_method_raises_before_a_request_leaves() -> None:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        route = router.route().mock(return_value=httpx.Response(200, json={"data": []}))
        client = _client()
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with pytest.raises(ForbiddenMethodError):
                await client.request(method, "/api/1.0/tasks")
        assert route.call_count == 0


@pytest.mark.req("REQ-098")
async def test_req098_there_is_no_live_lookup() -> None:
    with pytest.raises(ValueError, match="not available"):
        await _connector().live_lookup("task", "5001")
