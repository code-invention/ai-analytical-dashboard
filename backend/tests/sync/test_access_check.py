import socket
import ssl
from collections.abc import Callable

import httpx
import pytest

from aiad.admin.access_messages import FAILED, message_for
from aiad.sync.access_check import (
    AccessCheck,
    FailureClass,
    NotADatabaseError,
    Probe,
    run_probes,
)
from aiad.sync.http import RateLimitedError

SECRET = "synthetic-secret-0001"  # noqa: S105
SOURCE_ID = "synthetic-id-90210"


def _probe(handler: Callable[[httpx.Request], httpx.Response]) -> Probe:
    async def probe() -> httpx.Response:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="https://src.test") as client:
            return await client.get("/entities")

    return probe


def _answer(status: int) -> Probe:
    body = {"echo": SECRET, "id": SOURCE_ID, "message": f"Provided ID {SOURCE_ID} is a page"}
    return _probe(lambda _: httpx.Response(status, json=body))


def _raises(exc: Exception) -> Probe:
    def handler(_: httpx.Request) -> httpx.Response:
        raise exc

    return _probe(handler)


def _chained(exc: Exception, cause: BaseException) -> Exception:
    exc.__cause__ = cause
    return exc


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize(
    ("probe", "expected"),
    [
        (_answer(401), "access_rejected"),
        (_answer(403), "permission_missing"),
        (_answer(404), "address_not_found"),
        (_answer(302), "address_not_found"),
        (_answer(500), "unreachable"),
        (_answer(429), "rate_limited"),
        (_raises(RateLimitedError(f"{SECRET} {SOURCE_ID}")), "rate_limited"),
        (_raises(httpx.ConnectError(f"{SOURCE_ID} refused")), "unreachable"),
        (_raises(httpx.ReadTimeout(SECRET)), "timeout"),
        (_raises(httpx.ConnectError(SECRET)), "unreachable"),
        (_raises(_chained(httpx.ConnectError(SECRET), ssl.SSLError(SECRET))), "unreachable"),
        (
            _raises(_chained(httpx.ConnectError(SECRET), socket.gaierror(SECRET))),
            "address_not_found",
        ),
    ],
)
async def test_req090_each_failure_class_has_its_reviewed_message(
    probe: Probe, expected: FailureClass
) -> None:
    check = await run_probes([("users", probe)])
    assert check.failure_class == expected
    message = message_for("moco", check)
    assert message == FAILED[expected].format(
        source="MOCO", credential="key", entity=check.entity or "this data"
    )
    for text in (SECRET, SOURCE_ID, "302", "401", "403", "404", "429", "500"):
        assert text not in message


@pytest.mark.req("REQ-090")
async def test_req090_a_403_on_one_entity_names_that_entity_and_keeps_the_earlier_ones() -> None:
    check = await run_probes([("users", _answer(200)), ("time entries", _answer(403))])
    assert check == AccessCheck(False, "permission_missing", "time entries", ("users",))
    assert message_for("moco", check) == (
        "The key works, but it cannot read time entries. Use an account key with read access."
    )


@pytest.mark.req("REQ-090")
async def test_req090_a_404_after_the_first_entity_is_a_missing_permission() -> None:
    check = await run_probes([("users", _answer(200)), ("absences", _answer(404))])
    assert (check.failure_class, check.entity) == ("permission_missing", "absences")


@pytest.mark.req("REQ-090")
async def test_req090_a_page_id_is_not_a_database() -> None:
    async def page() -> httpx.Response:
        raise NotADatabaseError

    check = await run_probes([("pages", _answer(200)), ("the projects database", page)])
    assert (check.failure_class, check.entity) == ("not_a_database", "the projects database")


@pytest.mark.req("REQ-090")
async def test_req090_a_pass_names_everything_that_can_be_read() -> None:
    check = await run_probes(
        [("users", _answer(200)), ("absences", _answer(200)), ("time entries", _answer(200))]
    )
    assert check.ok
    assert message_for("moco", check) == (
        "MOCO accepted the key. AIAD can read users, absences and time entries."
    )


@pytest.mark.req("REQ-090")
async def test_req090_a_redirect_after_the_first_read_is_unreachable() -> None:
    check = await run_probes([("users", _answer(200)), ("absences", _answer(302))])
    assert (check.failure_class, check.readable) == ("unreachable", ("users",))


@pytest.mark.req("REQ-090")
async def test_req090_a_database_id_never_shows_in_the_not_a_database_message() -> None:
    async def page() -> httpx.Response:
        raise NotADatabaseError(SOURCE_ID)

    check = await run_probes([("the projects database", page)])
    message = message_for("teamos", check)
    assert check.failure_class == "not_a_database"
    assert SOURCE_ID not in message
    assert message == FAILED["not_a_database"].format(entity="the projects database")


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize("status", [400, 405, 410, 422])
async def test_req090_other_client_errors_are_not_a_missing_permission(status: int) -> None:
    check = await run_probes([("users", _answer(200)), ("absences", _answer(status))])
    assert (check.failure_class, check.entity) == ("unreachable", None)
    assert check.readable == ("users",)


def _refusal(message: str, status: int = 403) -> Probe:
    body = {"errors": [{"message": message, "help": f"https://src.test/help/{SOURCE_ID}"}]}
    return _probe(lambda _: httpx.Response(status, json=body))


@pytest.mark.req("REQ-090")
async def test_req090_a_refused_read_names_the_permission_that_the_source_lists() -> None:
    probe = _refusal("The following scopes must be present to fulfill this request: users:read.")
    check = await run_probes([("projects", _answer(200)), ("tasks", probe)])
    assert check == AccessCheck(
        False, "permission_missing", "tasks", ("projects",), ("users:read",)
    )
    assert message_for("asana", check) == (
        "The token works, but it cannot read tasks. "
        "Asana asks for the permission users:read. Contact IT Operations."
    )


@pytest.mark.req("REQ-090")
async def test_req090_two_listed_permissions_show_once_each_in_the_order_of_the_answer() -> None:
    probe = _refusal("One of these scopes must be present: teams:read, users:read, teams:read")
    check = await run_probes([("tasks", probe)])
    assert check.scopes == ("teams:read", "users:read")
    assert message_for("asana", check) == (
        "The token works, but it cannot read tasks. "
        "Asana asks for the permissions teams:read and users:read. Contact IT Operations."
    )


@pytest.mark.req("REQ-077")
@pytest.mark.req("REQ-070")
async def test_req077_only_permission_names_leave_the_answer_of_a_refused_read(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = (
        f"{SECRET} {SOURCE_ID} Users:Read users:readme x-users:read https://evil.test:read "
        f"a.b:read users:read.exe {'a' * 60}:read 9lives:read path/files:read "
        "alice:read@corp.example mail bob@acme:read token=abc_def:read <tag:read> tasks:write "
        "one:read two:delete three:read four:read five:read"
    )
    check = await run_probes([("tasks", _refusal(text))])
    assert check.scopes == ("tasks:write", "one:read", "two:delete", "three:read", "four:read")
    out = capsys.readouterr()
    shown = repr(check) + message_for("asana", check) + out.out + out.err
    for never in (
        SECRET, SOURCE_ID, "evil", "readme", "Users", "exe", "aaaa", "lives", "files",
        "alice", "acme", "abc_def", "tag",
    ):  # fmt: skip
        assert never not in shown
    assert "five" not in shown  # five names at most


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize(
    "probe",
    [
        _answer(403),  # a refusal that lists no permission
        _probe(lambda _: httpx.Response(403, content=b"\xff\xfe not json users")),
        _refusal("users:read", status=404),  # only a refused read (403) names a permission
    ],
)
async def test_req090_a_refusal_without_a_permission_name_keeps_its_message(probe: Probe) -> None:
    check = await run_probes([("users", _answer(200)), ("time entries", probe)])
    assert check == AccessCheck(False, "permission_missing", "time entries", ("users",))
    assert message_for("moco", check) == (
        "The key works, but it cannot read time entries. Use an account key with read access."
    )


@pytest.mark.req("REQ-090")
async def test_req090_a_listed_name_is_read_from_the_text_values_of_a_json_answer() -> None:
    body = {
        "errors": [
            {"message": "Add the scope \"users:read\" or 'teams:read'."},
            {"message": "(tasks:write)"},
        ],
        "scopes": ["projects:read", 7, None],
        "users:delete": "a key names a field, not a permission",
    }
    check = await run_probes([("tasks", _probe(lambda _: httpx.Response(403, json=body)))])
    assert check.scopes == ("users:read", "teams:read", "tasks:write", "projects:read")


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (" " * 1990 + "users:read", ("users:read",)),  # the name ends at the limit
        (" " * 1990 + "users:reader", ()),  # a longer word that crosses the limit is no name
        (" " * 1999 + "users:read", ("users:read",)),  # the name starts before the limit
        (" " * 2000 + "users:read", ()),  # the name starts after the limit
    ],
)
async def test_req077_a_word_at_the_search_limit_is_read_whole(
    text: str, expected: tuple[str, ...]
) -> None:
    probe = _probe(lambda _: httpx.Response(403, text=text))
    assert (await run_probes([("tasks", probe)])).scopes == expected


@pytest.mark.req("REQ-090")
async def test_req090_a_rejected_access_names_no_permission() -> None:
    check = await run_probes([("users", _refusal("tasks:read", status=401))])
    assert check == AccessCheck(False, "access_rejected", None, ())
