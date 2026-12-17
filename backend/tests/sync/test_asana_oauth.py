"""Asana with an OAuth access: scopes, an old token, the two dialog lists and a refused refresh.

No database: the token store is a scripted fake and Asana is a respx mock. Values are synthetic
(AIAD-503, REQ-099).
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx
from starlette.requests import Request

from aiad.admin import connectors
from aiad.admin.access_messages import message_for
from aiad.sync.budget import RequestBudget
from aiad.sync.factories import FACTORIES, ConnectorSetup
from aiad.sync.oauth_providers import provider_for
from aiad.sync.oauth_tokens import BearerSource, SourceAccessEnded
from sync.bearer import FakeBearer
from sync.oauth_clock import Clock, moved_clock_access

BASE = "https://app.asana.com"
OLD, NEW = "-".join(("test", "access", "old")), "-".join(("test", "access", "new"))
ISSUED = datetime(2030, 1, 1, tzinfo=UTC)
LATER = ISSUED + timedelta(hours=2)  # the access token lives one hour
ENDED = "The Asana access ended. Connect Asana again."
WORKSPACE, PROJECT = "9001", "1001"


def _setup(bearer: BearerSource, config: dict[str, Any] | None = None) -> ConnectorSetup:
    return ConnectorSetup(
        "asana",
        BASE,
        {"access_token": OLD, "refresh_token": "-".join(("test", "refresh"))},
        RequestBudget(limit=10_000, window_seconds=60),
        config or {},
        for_sync=True,
        refresh_bearer=bearer,
    )


def _respond(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/1.0/workspaces":
        return httpx.Response(200, json={"data": [{"gid": WORKSPACE, "name": "Synthetic Space"}]})
    if path == "/api/1.0/projects":
        row = {"gid": PROJECT, "name": "Synthetic Project", "archived": False}
        return httpx.Response(200, json={"data": [row]})
    if path == f"/api/1.0/projects/{PROJECT}":
        return httpx.Response(200, json={"data": {"gid": PROJECT, "name": "Synthetic Project"}})
    return httpx.Response(200, json={"data": []})  # tasks


@pytest.mark.req("REQ-099")
def test_req099_the_asana_entry_asks_for_three_read_scopes_with_pkce_and_stays_closed() -> None:
    entry = provider_for("asana")
    assert entry.scopes == ("workspaces:read", "projects:read", "tasks:read")
    assert entry.pkce is True
    assert entry.enabled is False  # until the check with the registered app passes


@pytest.mark.req("REQ-099")
async def test_req099_a_connection_test_with_a_token_older_than_one_hour_refreshes_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    access, refreshed = moved_clock_access(
        monkeypatch,
        Clock(LATER),
        access=OLD,
        expires_at=ISSUED + timedelta(hours=1),
        new_access=NEW,
        lifetime=timedelta(hours=1),
    )
    with respx.mock(base_url=BASE) as router:
        route = router.route().mock(side_effect=_respond)
        check, error_type = await connectors._run_check(FACTORIES["asana"], _setup(access))
    assert (check.ok, error_type) == (True, None)
    assert refreshed == [OLD]
    assert {c.request.headers["authorization"] for c in route.calls} == {f"Bearer {NEW}"}
    assert message_for("asana", check).startswith("Asana accepted the token.")


@pytest.mark.req("REQ-099")
async def test_req099_a_first_import_with_a_token_older_than_one_hour_works_without_the_admin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    access, refreshed = moved_clock_access(
        monkeypatch,
        Clock(LATER),
        access=OLD,
        expires_at=ISSUED + timedelta(hours=1),
        new_access=NEW,
        lifetime=timedelta(hours=1),
    )
    config = {"workspaceGid": WORKSPACE, "projects": [PROJECT]}
    with respx.mock(base_url=BASE) as router:
        route = router.route().mock(side_effect=_respond)
        async with FACTORIES["asana"](_setup(access, config)) as connector:
            records = [r async for page in connector.backfill(None) for r in page.records]
        sent = {c.request.headers["authorization"] for c in route.calls}
    assert [r.entity for r in records] == ["project"]
    assert refreshed == [OLD]
    assert sent == {f"Bearer {NEW}"}


def _request(path: str) -> Request:
    return Request(
        {"type": "http", "method": "GET", "path": path, "headers": [], "query_string": b""}
    )


def _lists(monkeypatch: pytest.MonkeyPatch, bearer: BearerSource) -> None:
    async def prepared(*_: Any, **__: Any) -> Any:
        return FACTORIES["asana"], _setup(bearer)

    monkeypatch.setattr(connectors, "_connector_setup", prepared)


async def _both(monkeypatch: pytest.MonkeyPatch, bearer: BearerSource) -> list[Any]:
    _lists(monkeypatch, bearer)
    admin: Any = None
    return [
        await connectors.list_asana_workspaces(_request("/w"), admin),
        await connectors.list_asana_projects(_request("/p"), admin, WORKSPACE),
    ]


@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-070")
async def test_req099_each_list_refreshes_once_after_a_401_and_the_answer_holds_no_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for call in ("workspaces", "projects"):
        bearer = FakeBearer(OLD, [NEW])
        _lists(monkeypatch, bearer)
        admin: Any = None
        with respx.mock(base_url=BASE) as router:
            route = router.route().mock(
                side_effect=lambda r: (
                    httpx.Response(401)
                    if r.headers["authorization"] == f"Bearer {OLD}"
                    else _respond(r)
                )
            )
            response = await (
                connectors.list_asana_workspaces(_request("/w"), admin)
                if call == "workspaces"
                else connectors.list_asana_projects(_request("/p"), admin, WORKSPACE)
            )
        body = bytes(response.body).decode()
        assert response.status_code == 200, call
        assert json.loads(body)[0]["name"] in ("Synthetic Space", "Synthetic Project")
        assert bearer.refused == [OLD]
        assert [c.request.headers["authorization"] for c in route.calls] == [
            f"Bearer {OLD}",
            f"Bearer {NEW}",
        ]
        assert OLD not in body + repr(response.headers)
        assert NEW not in body + repr(response.headers)


class _Refused:
    held = OLD

    async def token(self) -> str:
        return OLD

    async def refresh(self, refused: str) -> str:
        raise SourceAccessEnded(f"token {refused} ended")


@pytest.mark.req("REQ-099")
@pytest.mark.req("REQ-090")
async def test_req099_a_refused_refresh_gives_the_access_ended_text_on_the_card_and_both_lists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with respx.mock(base_url=BASE) as router:
        router.route().respond(401)
        check, error_type = await connectors._run_check(FACTORIES["asana"], _setup(_Refused()))
        card = bytes(connectors._result("asana", check, error_type).body)
        lists = await _both(monkeypatch, _Refused())
    assert (check.ok, check.failure_class) == (False, "access_ended")
    assert json.loads(card)["message"] == ENDED
    for response in lists:
        body = bytes(response.body).decode()
        assert response.status_code == 409
        assert json.loads(body)["detail"] == ENDED
        assert OLD not in body
