"""Jira sign-in: the site after the callback, the site list and the site choice (AIAD-507).

Atlassian is a fake (httpx mock transport for the token endpoint, respx for the API). The
provider entry is enabled by the test, as in test_oauth_routes. All values are synthetic.
"""

import json
from typing import Any

import httpx
import pytest
import respx
import structlog
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import KEY, A, _client, _stored
from admin.test_notion_oauth import (
    ACCESS,
    ACCESS_2,
    CODE,
    REFRESH,
    REFRESH_2,
    web_session,
)
from admin.test_oauth_routes import _app, _callback, _enable, _settings, _start
from aiad.admin.oauth import jira_config_after_sign_in
from aiad.sync.credentials import parse_key, seal
from aiad.sync.oauth_tokens import OAuthClient

__all__ = ["web_session"]  # the fixture of the Notion tests, used by name

CLOUD = "0a1b2c3d-1111-2222-3333-444455556666"
OTHER = "9f8e7d6c-1111-2222-3333-444455556666"
SITE = "https://synthetic.atlassian.net"
OTHER_SITE = "https://second-synthetic.atlassian.net"
ONE = [{"id": CLOUD, "url": SITE, "name": "Synthetic Org", "avatarUrl": "https://a.example/x.png"}]
TWO = [*ONE, {"id": OTHER, "url": OTHER_SITE, "name": "Second Org"}]
ONE_SITE = [(CLOUD, SITE)]
TWO_SITES = [(CLOUD, SITE), (OTHER, OTHER_SITE)]
GONE = "5e5e5e5e-1111-2222-3333-444455556666"
SITES_API = "https://api.atlassian.com/oauth/token/accessible-resources"
JIRA = "/api/admin/connectors/jira"
CONFIG = "SELECT config FROM app.connector WHERE tenant_id = 'code-invention' AND source = 'jira'"
AUDIT = "SELECT tool_name FROM app.audit_event WHERE step_type = 'admin_change' ORDER BY tool_name"
PAYLOADS = "SELECT payload FROM app.job WHERE kind = 'sync.reconcile'"
SUMMARY = (
    "SELECT input_summary FROM app.audit_event WHERE step_type = 'admin_change'"
    " AND tool_name = 'connector.selection_changed'"
)
SECRETS = (CODE, ACCESS, ACCESS_2, REFRESH, REFRESH_2)


def _token_client(app: Any, answer: httpx.Response | None = None) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return answer or httpx.Response(
            200, json={"access_token": ACCESS, "refresh_token": REFRESH, "expires_in": 3600}
        )

    app.state.oauth_clients = {
        "jira": OAuthClient(app.state.settings, "jira", httpx.MockTransport(handler))
    }
    return seen


@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    ("stored", "sites", "expected"),
    [
        # One site: stored with its address; the keys of the same site stay.
        ({}, ONE_SITE, {"cloudId": CLOUD, "baseUrl": SITE}),
        (
            {"projects": ["SYN"], "sprintField": "customfield_1", "baseUrl": SITE},
            ONE_SITE,
            {
                "projects": ["SYN"],
                "sprintField": "customfield_1",
                "cloudId": CLOUD,
                "baseUrl": SITE,
            },
        ),
        # One site that is not the stored one: its projects and sprint field are not kept.
        (
            {
                "projects": ["SYN"],
                "sprintField": "customfield_1",
                "baseUrl": OTHER_SITE,
                "areas": 1,
            },
            ONE_SITE,
            {"areas": 1, "cloudId": CLOUD, "baseUrl": SITE},
        ),
        # Several sites or none: a stored site stays only when the new access covers it.
        (
            {"cloudId": OTHER, "baseUrl": OTHER_SITE},
            TWO_SITES,
            {"cloudId": OTHER, "baseUrl": OTHER_SITE},
        ),
        (
            {"cloudId": GONE, "baseUrl": SITE, "projects": ["SYN"]},
            TWO_SITES,
            {"baseUrl": SITE, "projects": ["SYN"]},
        ),
        ({"cloudId": CLOUD, "baseUrl": SITE}, [], {"baseUrl": SITE}),
        ({"projects": ["SYN"], "baseUrl": SITE}, TWO_SITES, {"projects": ["SYN"], "baseUrl": SITE}),
    ],
)
def test_req097_the_config_after_a_sign_in_never_keeps_a_site_or_projects_of_another_access(
    stored: dict[str, Any], sites: list[tuple[str, str]], expected: dict[str, Any]
) -> None:
    before = dict(stored)
    assert jira_config_after_sign_in(stored, sites) == expected
    assert stored == before  # the stored mapping is not changed in place


def _seed_access(migrated_url: str, config: dict[str, Any] | None = None) -> None:
    values = {"access_token": ACCESS, "refresh_token": REFRESH}
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'jira', :b, 'oauth')"
            ),
            {"t": A, "b": seal(parse_key(KEY), A, "jira", values)},
        )
        if config is not None:
            conn.execute(
                text(
                    "INSERT INTO app.connector (tenant_id, source, config)"
                    " VALUES (:t, 'jira', CAST(:c AS jsonb))"
                ),
                {"t": A, "c": json.dumps(config)},
            )
    engine.dispose()


async def _sign_in(app: Any, rows: list[dict[str, Any]]) -> httpx.Response:
    state = (await _start(app, "jira")).params["state"]
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=rows)
        return await _callback(app, "jira", code=CODE, state=state)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-070")
async def test_req097_one_site_is_stored_with_id_and_address_and_no_name_or_avatar(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    with structlog.testing.capture_logs() as logs:
        response = await _sign_in(app, ONE)
    assert response.status_code == 303
    assert response.headers["location"] == "/admin/data-sources?connect=jira&step=2"
    assert _stored(migrated_url, CONFIG) == [({"cloudId": CLOUD, "baseUrl": SITE},)]
    assert not any(v in repr(logs) + response.text for v in SECRETS)
    assert "Synthetic Org" not in json.dumps(
        _stored(migrated_url, "SELECT config FROM app.connector")
    )


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_one_site_keeps_the_other_config_keys(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_access(migrated_url, {"projects": ["SYN"], "baseUrl": SITE})
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    await _sign_in(app, ONE)
    assert _stored(migrated_url, CONFIG) == [
        ({"projects": ["SYN"], "cloudId": CLOUD, "baseUrl": SITE},)
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_sign_in_for_another_site_removes_the_projects_of_the_old_site(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_access(migrated_url, {"projects": ["SYN"], "cloudId": OTHER, "baseUrl": OTHER_SITE})
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    await _sign_in(app, ONE)
    assert _stored(migrated_url, CONFIG) == [({"cloudId": CLOUD, "baseUrl": SITE},)]
    # The audit trail shows the removed selection, not only the replaced access (REQ-055).
    assert _stored(migrated_url, AUDIT) == [
        ("connector.access_replaced",),
        ("connector.selection_changed",),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_sign_in_with_several_sites_removes_a_site_that_the_access_does_not_cover(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_access(migrated_url, {"projects": ["SYN"], "cloudId": GONE, "baseUrl": SITE})
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    await _sign_in(app, TWO)
    assert _stored(migrated_url, CONFIG) == [({"projects": ["SYN"], "baseUrl": SITE},)]
    # The selection stays, so no selection change is in the audit trail.
    assert _stored(migrated_url, AUDIT) == [("connector.access_replaced",)]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("rows", [TWO, [], [{"id": "bad", "url": SITE}]])
async def test_req097_two_sites_or_none_store_no_site(
    app_engine: AsyncEngine,
    migrated_url: str,
    web_session: None,
    monkeypatch: pytest.MonkeyPatch,
    rows: list[dict[str, Any]],
) -> None:
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    response = await _sign_in(app, rows)
    assert response.headers["location"] == "/admin/data-sources?connect=jira&step=2"
    assert _stored(migrated_url, CONFIG) == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == [(1,)]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_a_failed_site_read_keeps_the_sign_in_and_stores_no_site(
    app_engine: AsyncEngine, migrated_url: str, web_session: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    _token_client(app)
    state = (await _start(app, "jira")).params["state"]
    with respx.mock() as router:
        router.get(SITES_API).respond(500, text=f"leak {ACCESS}")
        response = await _callback(app, "jira", code=CODE, state=state)
    assert response.headers["location"] == "/admin/data-sources?connect=jira&step=2"
    assert _stored(migrated_url, CONFIG) == []
    assert len(_stored(migrated_url, "SELECT 1 FROM app.connector_credential")) == 1


def _sites_app(app_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch) -> Any:
    _enable(monkeypatch, "jira")
    app = _app(app_engine, _settings("jira"))
    app.state.oauth_clients = {
        "jira": OAuthClient(
            app.state.settings,
            "jira",
            httpx.MockTransport(
                lambda _: httpx.Response(
                    200, json={"access_token": ACCESS_2, "refresh_token": REFRESH_2}
                )
            ),
        )
    }
    return app


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-070")
async def test_req097_the_site_list_refreshes_once_after_a_401_and_shows_no_token(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_access(migrated_url)
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock() as router:
        route = router.get(SITES_API)
        route.side_effect = [httpx.Response(401), httpx.Response(200, json=TWO)]
        async with _client(app) as client:
            response = await client.get(f"{JIRA}/sites")
    assert response.status_code == 200
    assert response.json() == [
        {"id": CLOUD, "url": SITE, "selectionKept": True},
        {"id": OTHER, "url": OTHER_SITE, "selectionKept": True},
    ]
    sent = [c.request.headers["authorization"] for c in route.calls]
    assert sent == [f"Bearer {ACCESS}", f"Bearer {ACCESS_2}"]
    assert not any(v in response.text for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_the_sites_route_needs_a_sign_in_not_a_key(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector_credential (tenant_id, source, ciphertext, kind)"
                " VALUES (:t, 'jira', :b, 'api_key')"
            ),
            {"t": A, "b": seal(parse_key(KEY), A, "jira", {"secret": "k", "account": "a"})},
        )
    engine.dispose()
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock(assert_all_called=False) as router:
        route = router.route().respond(200, json=TWO)
        async with _client(app) as client:
            response = await client.get(f"{JIRA}/sites")
    assert response.status_code == 409
    assert response.json()["detail"] == "Jira is not connected with a sign-in."
    assert not route.called  # a key is never sent to the Atlassian gateway


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("route", ["sites", "projects"])
async def test_req097_a_refused_refresh_gives_the_access_ended_text_on_each_jira_list(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    _seed_access(migrated_url, {"baseUrl": SITE, "cloudId": CLOUD})
    app = _sites_app(app_engine, monkeypatch)
    app.state.oauth_clients = {
        "jira": OAuthClient(
            app.state.settings,
            "jira",
            httpx.MockTransport(lambda _: httpx.Response(400, json={"error": "invalid_grant"})),
        )
    }
    with respx.mock(assert_all_called=False) as router:
        router.route().respond(401)
        async with _client(app) as client:
            response = await client.get(f"{JIRA}/{route}")
    assert response.status_code == 409
    assert response.json()["detail"] == "The Jira access ended. Connect Jira again."
    assert not any(v in response.text for v in SECRETS)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.parametrize(
    ("config", "kept"),
    [
        # The stored projects belong to SITE: only that site keeps them.
        ({"projects": ["SYN"], "baseUrl": SITE}, {CLOUD: True, OTHER: False}),
        # No project is selected, or no site is stored: nothing can be lost.
        ({"projects": [], "baseUrl": SITE}, {CLOUD: True, OTHER: True}),
        ({"projects": ["SYN"]}, {CLOUD: True, OTHER: True}),
    ],
)
async def test_req097_the_site_list_says_which_site_keeps_the_project_selection(
    app_engine: AsyncEngine,
    migrated_url: str,
    monkeypatch: pytest.MonkeyPatch,
    config: dict[str, Any],
    kept: dict[str, bool],
) -> None:
    _seed_access(migrated_url, config)
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=TWO)
        async with _client(app) as client:
            response = await client.get(f"{JIRA}/sites")
    assert {row["id"]: row["selectionKept"] for row in response.json()} == kept


async def _put(app: Any, body: dict[str, Any]) -> httpx.Response:
    async with _client(app) as client:
        return await client.put(JIRA, json=body)


@pytest.mark.integration
@pytest.mark.req("REQ-097")
async def test_req097_put_stores_the_chosen_site_with_the_address_from_the_list(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_access(migrated_url)
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=TWO)
        response = await _put(app, {"cloudId": OTHER})
    assert response.status_code == 200
    assert _stored(migrated_url, CONFIG) == [({"cloudId": OTHER, "baseUrl": OTHER_SITE},)]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-010")
async def test_req097_put_for_another_site_needs_the_projects_of_that_site(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored = {
        "projects": ["SYN"],
        "sprintField": "customfield_1",
        "cloudId": CLOUD,
        "baseUrl": SITE,
    }
    _seed_access(migrated_url, stored)
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=TWO)
        refused = await _put(app, {"cloudId": OTHER})
        same_site = await _put(app, {"cloudId": CLOUD})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Send the projects of the new site with it."
    assert same_site.status_code == 200
    assert _stored(migrated_url, CONFIG) == [(stored,)]
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=TWO)
        moved = await _put(app, {"cloudId": OTHER, "projects": ["NEW"], "confirmRemoval": True})
    assert moved.status_code == 200
    # The sprint field of the old site is not kept: the default applies on the new site.
    assert _stored(migrated_url, CONFIG) == [
        ({"projects": ["NEW"], "cloudId": OTHER, "baseUrl": OTHER_SITE},)
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-097")
@pytest.mark.req("REQ-010")
async def test_req097_put_for_another_site_with_no_projects_removes_the_old_selection(
    app_engine: AsyncEngine, migrated_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The call of the site step when `selectionKept` is false (AIAD-508)."""
    stored = {
        "projects": ["SYN"],
        "sprintField": "customfield_1",
        "cloudId": CLOUD,
        "baseUrl": SITE,
    }
    _seed_access(migrated_url, stored)
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock() as router:
        router.get(SITES_API).respond(200, json=TWO)
        moved = await _put(app, {"cloudId": OTHER, "projects": [], "confirmRemoval": True})
    assert moved.status_code == 200
    assert _stored(migrated_url, CONFIG) == [
        ({"projects": [], "cloudId": OTHER, "baseUrl": OTHER_SITE},)
    ]
    assert _stored(migrated_url, PAYLOADS) == [({"source": "jira", "deselectedProjects": ["SYN"]},)]
    assert _stored(migrated_url, SUMMARY) == [("source=jira removal_confirmed=true",)]


@pytest.mark.integration
@pytest.mark.req("REQ-068")
@pytest.mark.parametrize(
    ("body", "list_calls"),
    [
        # Well formed, not in the list: only the live list can refuse it.
        ({"cloudId": "1b2c3d4e-1111-2222-3333-444455556666"}, 1),
        # A wrong form is refused before any request leaves the process.
        ({"cloudId": "not-a-cloud-id"}, 0),
        ({"cloudId": CLOUD + "\n"}, 0),
        ({"cloudId": CLOUD, "baseUrl": "https://api.atlassian.com"}, 0),  # the address is no key
    ],
)
async def test_req068_a_cloud_id_outside_the_list_or_of_the_wrong_form_is_422_and_stores_nothing(
    app_engine: AsyncEngine,
    migrated_url: str,
    monkeypatch: pytest.MonkeyPatch,
    body: dict[str, Any],
    list_calls: int,
) -> None:
    _seed_access(migrated_url, {"projects": ["SYN"]})
    app = _sites_app(app_engine, monkeypatch)
    with respx.mock(assert_all_called=False) as router:
        route = router.get(SITES_API).respond(200, json=TWO)
        response = await _put(app, body)
    assert response.status_code == 422
    assert route.call_count == list_calls
    assert _stored(migrated_url, CONFIG) == [({"projects": ["SYN"]},)]
