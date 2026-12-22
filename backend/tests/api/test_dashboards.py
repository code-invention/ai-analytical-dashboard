"""Dashboards, widgets, layout, shares and copy on a migrated database (REQ-033, REQ-026)."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from db.conftest import migrated_url, owner_url  # noqa: F401
from isolation.support import role_url

pytestmark = pytest.mark.integration

T, OTHER = "futurebrains", "ew-tec"
OWNER, VIEWER, ADMIN_ONLY, STRANGER = (f"00000000-0000-0000-0000-00000000010{n}" for n in range(4))
NOBODY = "00000000-0000-0000-0000-0000000000ff"
_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_USERS = (
    (OWNER, T, "management"),
    (VIEWER, T, "management"),
    (ADMIN_ONLY, T, "admin"),
    (STRANGER, OTHER, "management"),
)
SPEC: dict[str, Any] = {
    "spec_version": 1,
    "type": "kpi",
    "title": "Synthetic hours",
    "query": {"metric": "hours"},
    "layout": {"w": 4, "h": 3},
}

Client = Callable[..., Any]


@asynccontextmanager
async def client_as(
    url: str, user: str, tenant: str = T, roles: tuple[str, ...] = ("management",)
) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(url, "aiad_app", "AIAD_APP_DB_PASSWORD"))

    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, user, roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    app = create_app(settings, engine=engine, session_lookup=lookup)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    ) as http:
        yield http
    await engine.dispose()


def _wipe(owner: Any) -> None:
    with owner.begin() as conn:
        for table in ("widget", "dashboard_share", "dashboard", "user_account"):
            conn.execute(text(f"DELETE FROM app.{table}"))  # noqa: S608


@pytest.fixture
def db(migrated_url: str) -> Any:  # noqa: F811
    owner = create_engine(migrated_url)
    _wipe(owner)
    with owner.begin() as conn:
        for user_id, tenant, role in _USERS:
            conn.execute(
                text(
                    "INSERT INTO app.user_account (user_id, tenant_id, entra_object_id,"
                    " display_name, email, roles)"
                    " VALUES (:u, :t, :o, 'Synthetic', 's@example.test',"
                    " ARRAY[:r])"
                ),
                {"u": user_id, "o": user_id, "t": tenant, "r": role},
            )
    yield migrated_url
    _wipe(owner)
    owner.dispose()


async def _dashboard(http: httpx.AsyncClient, with_widget: bool = True) -> dict[str, Any]:
    created: dict[str, Any] = (
        await http.post("/api/dashboards", json={"title": "Synthetic board"})
    ).json()
    if with_widget:
        await http.post(f"/api/dashboards/{created['id']}/widgets", json=SPEC)
    return created


@pytest.mark.req("REQ-033")
async def test_req033_create_a_dashboard_and_add_a_widget_saves_it_as_mine(db: str) -> None:
    async with client_as(db, OWNER) as http:
        created = await http.post("/api/dashboards", json={"title": "Synthetic board"})
        assert created.status_code == 201
        board = created.json()
        added = await http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC)
        listing = (await http.get("/api/dashboards")).json()
        detail = (await http.get(f"/api/dashboards/{board['id']}")).json()

    assert added.status_code == 201
    assert listing == [
        {
            "id": board["id"],
            "title": "Synthetic board",
            "kind": "own",
            "editable": True,
            "prebuilt": False,
        }
    ]
    assert [w["spec"]["title"] for w in detail["widgets"]] == ["Synthetic hours"]


@pytest.mark.req("REQ-033")
async def test_req033_a_shared_user_can_open_but_not_edit(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        shared = await http.post(
            f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER]}
        )
        widget_id = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]["id"]
    assert shared.status_code == 204

    async with client_as(db, VIEWER) as http:
        opened = await http.get(f"/api/dashboards/{board['id']}")
        listing = (await http.get("/api/dashboards")).json()
        attempts = [
            await http.put(f"/api/dashboards/{board['id']}", json={"title": "Mine now"}),
            await http.delete(f"/api/dashboards/{board['id']}"),
            await http.put(f"/api/dashboards/{board['id']}/layout", json=[]),
            await http.post(f"/api/dashboards/{board['id']}/shares", json={"userIds": [OWNER]}),
            await http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC),
            await http.put(f"/api/widgets/{widget_id}", json=SPEC),
            await http.delete(f"/api/widgets/{widget_id}"),
        ]

    assert opened.status_code == 200
    assert opened.json()["editable"] is False
    assert listing[0]["kind"] == "shared"
    assert [a.status_code for a in attempts] == [403] * 7


@pytest.mark.req("REQ-033")
async def test_req033_an_unshared_dashboard_is_not_found_for_other_users(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)

    async with client_as(db, VIEWER) as http:
        opened = await http.get(f"/api/dashboards/{board['id']}")
        listing = await http.get("/api/dashboards")
        copied = await http.post(f"/api/dashboards/{board['id']}/copy")

    assert opened.status_code == 404
    assert listing.json() == []
    assert copied.status_code == 404


@pytest.mark.req("REQ-033")
@pytest.mark.parametrize("target", [STRANGER, ADMIN_ONLY, OWNER, NOBODY])
async def test_req033_sharing_with_a_bad_target_returns_422_and_shares_nothing(
    db: str, target: str
) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        response = await http.post(
            f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER, target]}
        )

    assert response.status_code == 422
    async with client_as(db, VIEWER) as http:
        assert (await http.get(f"/api/dashboards/{board['id']}")).status_code == 404


@pytest.mark.req("REQ-033")
async def test_req033_a_user_of_another_tenant_never_sees_the_dashboard(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)

    async with client_as(db, STRANGER, OTHER) as http:
        opened = await http.get(f"/api/dashboards/{board['id']}")
        listing = await http.get("/api/dashboards")

    assert opened.status_code == 404
    assert listing.json() == []


@pytest.mark.req("REQ-033")
async def test_req033_copy_makes_my_own_dashboard_with_the_widgets_and_no_shares(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        await http.post(f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER]})

    async with client_as(db, VIEWER) as http:
        copied = await http.post(f"/api/dashboards/{board['id']}/copy")
        body = copied.json()
        editable = await http.put(f"/api/dashboards/{body['id']}", json={"title": "Mine"})

    assert copied.status_code == 201
    assert body["id"] != board["id"]
    assert body["title"] == "Copy of Synthetic board"
    assert body["editable"] is True
    assert [w["spec"]["title"] for w in body["widgets"]] == ["Synthetic hours"]
    assert editable.status_code == 200


@pytest.mark.req("REQ-033")
async def test_req033_rename_and_delete_remove_the_dashboard_and_its_widgets(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        renamed = await http.put(f"/api/dashboards/{board['id']}", json={"title": "Renamed"})
        deleted = await http.delete(f"/api/dashboards/{board['id']}")
        after = await http.get(f"/api/dashboards/{board['id']}")

    assert renamed.json()["title"] == "Renamed"
    assert deleted.status_code == 204
    assert after.status_code == 404
    owner = create_engine(db)
    with owner.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM app.widget")).scalar_one() == 0
    owner.dispose()


@pytest.mark.req("REQ-033")
@pytest.mark.parametrize("roles", [("admin",), ()])
async def test_req033_the_endpoints_need_the_management_role(
    db: str, roles: tuple[str, ...]
) -> None:
    async with client_as(db, ADMIN_ONLY, roles=roles) as http:
        response = await http.get("/api/dashboards")

    assert response.status_code == 403


@pytest.mark.req("REQ-026")
async def test_req026_the_owner_saves_the_layout_and_it_reloads(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        widget_id = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]["id"]
        saved = await http.put(
            f"/api/dashboards/{board['id']}/layout",
            json=[{"widgetId": widget_id, "x": 6, "y": 2, "w": 6, "h": 5}],
        )
        widget = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]

    assert saved.status_code == 204
    assert (widget["x"], widget["y"]) == (6, 2)
    assert widget["spec"]["layout"] == {"w": 6, "h": 5}


@pytest.mark.req("REQ-026")
async def test_req026_a_layout_that_lists_one_widget_leaves_the_other_where_it_was(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http, with_widget=False)
        for query in ({"metric": "hours"}, {"metric": "pipeline"}):
            await http.post(
                f"/api/dashboards/{board['id']}/widgets",
                json={**SPEC, "query": query, "layout": {"w": 3, "h": 2}},
            )
        shown, hidden = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"]
        saved = await http.put(
            f"/api/dashboards/{board['id']}/layout",
            json=[{"widgetId": shown["id"], "x": 6, "y": 4, "w": 5, "h": 6}],
        )
        after = {
            w["id"]: w for w in (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"]
        }

    assert saved.status_code == 204
    assert (after[shown["id"]]["x"], after[shown["id"]]["y"]) == (6, 4)
    kept = after[hidden["id"]]
    assert (kept["x"], kept["y"], kept["spec"]["layout"]) == (
        hidden["x"],
        hidden["y"],
        {"w": 3, "h": 2},
    )


@pytest.mark.req("REQ-026")
@pytest.mark.parametrize(
    "item",
    [
        {"widgetId": NOBODY, "x": 0, "y": 0, "w": 4, "h": 3},
        {"widgetId": "not-a-uuid", "x": 0, "y": 0, "w": 4, "h": 3},
        {"widgetId": NOBODY, "x": 0, "y": 0, "w": 13, "h": 3},
    ],
)
async def test_req026_a_bad_layout_returns_422_and_changes_nothing(
    db: str, item: dict[str, Any]
) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        before = (await http.get(f"/api/dashboards/{board['id']}")).json()
        response = await http.put(f"/api/dashboards/{board['id']}/layout", json=[item])
        after = (await http.get(f"/api/dashboards/{board['id']}")).json()

    assert response.status_code == 422
    assert after == before


@pytest.mark.req("REQ-026")
async def test_req026_a_layout_naming_a_widget_twice_returns_422(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        wid = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]["id"]
        item = {"widgetId": wid, "x": 0, "y": 0, "w": 4, "h": 3}
        response = await http.put(f"/api/dashboards/{board['id']}/layout", json=[item, item])

    assert response.status_code == 422


@pytest.mark.req("REQ-024")
@pytest.mark.parametrize(
    "bad",
    [
        {**SPEC, "type": "pie"},
        {**SPEC, "query": {"metric": "hours", "sql": "SELECT 1"}},
        {**SPEC, "query": {"metric": "hours", "dataset": "00000000-0000-0000-0000-000000000001"}},
    ],
)
async def test_req024_an_invalid_widget_spec_returns_422_and_saves_nothing(
    db: str, bad: dict[str, Any]
) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http, with_widget=True)
        widget_id = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]["id"]
        added = await http.post(f"/api/dashboards/{board['id']}/widgets", json=bad)
        replaced = await http.put(f"/api/widgets/{widget_id}", json=bad)
        detail = (await http.get(f"/api/dashboards/{board['id']}")).json()

    assert (added.status_code, replaced.status_code) == (422, 422)
    assert [w["spec"]["title"] for w in detail["widgets"]] == ["Synthetic hours"]
    assert detail["widgets"][0]["spec"]["type"] == "kpi"


@pytest.mark.req("REQ-024")
async def test_req024_the_owner_replaces_and_deletes_a_widget(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        widget_id = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]["id"]
        replaced = await http.put(f"/api/widgets/{widget_id}", json={**SPEC, "title": "Changed"})
        deleted = await http.delete(f"/api/widgets/{widget_id}")
        missing = await http.delete(f"/api/widgets/{widget_id}")
        detail = (await http.get(f"/api/dashboards/{board['id']}")).json()

    assert replaced.json()["spec"]["title"] == "Changed"
    assert deleted.status_code == 204
    assert missing.status_code == 404
    assert detail["widgets"] == []


@pytest.mark.req("REQ-043")
@pytest.mark.parametrize("write", ["add", "replace", "delete", "layout"])
async def test_req043_each_widget_write_waits_for_an_open_write_to_the_dashboard(
    db: str, write: str
) -> None:
    """Apply holds the dashboard from its check against the preview to its last step. A
    widget write of the user that did not wait could land between the two."""
    engine = create_engine(db)
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        widget = (await http.get(f"/api/dashboards/{board['id']}")).json()["widgets"][0]
        calls = {
            "add": lambda: http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC),
            "replace": lambda: http.put(f"/api/widgets/{widget['id']}", json=SPEC),
            "delete": lambda: http.delete(f"/api/widgets/{widget['id']}"),
            "layout": lambda: http.put(f"/api/dashboards/{board['id']}/layout", json=[]),
        }
        with engine.begin() as other:
            other.execute(text("SELECT 1 FROM app.dashboard FOR NO KEY UPDATE"))
            request = asyncio.create_task(calls[write]())
            await asyncio.sleep(0.5)
            waited = not request.done()
        response = await request
    engine.dispose()

    assert waited
    assert response.is_success


@pytest.mark.req("REQ-024")
async def test_req024_new_widgets_stack_below_the_existing_ones(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        second = await http.post(f"/api/dashboards/{board['id']}/widgets", json=SPEC)

    assert (second.json()["x"], second.json()["y"]) == (0, 3)


@pytest.mark.req("REQ-033")
async def test_req033_the_database_blocks_a_write_by_a_shared_user(db: str) -> None:
    """RLS holds even if the service check were missing: the viewer updates zero rows."""
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        await http.post(f"/api/dashboards/{board['id']}/shares", json={"userIds": [VIEWER]})

    engine = create_async_engine(role_url(db, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "SELECT set_config('app.tenant_id', :t, true), set_config('app.user_id', :u, true),"
                " set_config('app.roles', 'management', true)"
            ),
            {"t": T, "u": VIEWER},
        )
        updated = await conn.execute(text("UPDATE app.dashboard SET title = 'x'"))
        deleted = await conn.execute(text("DELETE FROM app.widget"))
    await engine.dispose()

    assert (updated.rowcount, deleted.rowcount) == (0, 0)


def _spec_for(query: dict[str, Any]) -> dict[str, Any]:
    return {**SPEC, "query": query}


@pytest.mark.req("REQ-033")
@pytest.mark.req("REQ-024")
async def test_req033_each_widget_names_the_sources_of_its_metric(db: str) -> None:
    queries = [
        {"metric": "hours"},
        {"metric": "pipeline"},
        {"metric": "delivery_health"},
        {"dataset": "00000000-0000-0000-0000-0000000000d1"},
    ]
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http, with_widget=False)
        for query in queries:
            added = await http.post(f"/api/dashboards/{board['id']}/widgets", json=_spec_for(query))
            assert added.status_code == 201
        detail = (await http.get(f"/api/dashboards/{board['id']}")).json()

    by_title = {
        (w["spec"]["query"].get("metric") or w["spec"]["query"].get("dataset")): w["sources"]
        for w in detail["widgets"]
    }
    assert by_title == {
        "hours": ["moco"],
        "pipeline": ["hubspot"],
        "delivery_health": ["jira"],
        "00000000-0000-0000-0000-0000000000d1": [],
    }


@pytest.mark.req("REQ-033")
async def test_req033_a_stored_spec_that_does_not_validate_gives_no_sources(db: str) -> None:
    async with client_as(db, OWNER) as http:
        board = await _dashboard(http)
        owner = create_engine(db)
        with owner.begin() as conn:
            conn.execute(
                text("UPDATE app.widget SET spec = CAST(:s AS jsonb)"),
                {"s": '{"query": {"metric": "hours", "bogus": 1}}'},
            )
        owner.dispose()
        response = await http.get(f"/api/dashboards/{board['id']}")

    assert response.status_code == 200
    assert [w["sources"] for w in response.json()["widgets"]] == [[]]
