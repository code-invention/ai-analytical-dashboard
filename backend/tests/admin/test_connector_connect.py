"""The connect endpoint: test the unsaved access, store it only after a pass (AIAD-370)."""

import json

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_credentials import API_TOKEN, KEY, OK, A, B, _app, _client, _Factory, _stored
from aiad.sync.access_check import AccessCheck
from aiad.sync.credentials import parse_key, unseal

MOCO = "/api/admin/connectors/moco/connect"
JIRA = "/api/admin/connectors/jira/connect"
BODY = {"baseUrl": "acme.mocoapp.com", "secret": API_TOKEN}
FAIL = AccessCheck(False, "access_rejected", None, ())
CREDENTIALS = (
    "SELECT ciphertext FROM app.connector_credential WHERE source = '{s}' AND tenant_id = '{t}'"
)
AUDIT = "SELECT tool_name FROM app.audit_event WHERE step_type = 'admin_change' ORDER BY tool_name"


def _secret(url: str, tenant: str = A, source: str = "moco") -> str:
    [(blob,)] = _stored(url, CREDENTIALS.format(s=source, t=tenant))
    return unseal(parse_key(KEY), tenant, source, bytes(blob))["secret"]


@pytest.mark.integration
@pytest.mark.req("REQ-089")
@pytest.mark.req("REQ-002")
async def test_req089_a_failing_test_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, factories={"moco": _Factory(FAIL)})) as client:
        response = await client.post(MOCO, json=BODY)
    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert response.json()["failureClass"] == "access_rejected"
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'moco'") == []
    assert _stored(migrated_url, AUDIT) == []


@pytest.mark.integration
@pytest.mark.req("REQ-089")
@pytest.mark.req("REQ-002")
async def test_req089_a_pass_stores_the_access_encrypted_with_the_address_and_one_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        response = await client.post(MOCO, json=BODY)
    assert response.json()["ok"] is True
    assert factory.setups[0].credentials == {"secret": API_TOKEN}
    assert _secret(migrated_url) == API_TOKEN
    [(config,)] = _stored(migrated_url, "SELECT config::text FROM app.connector")
    assert json.loads(config) == {"baseUrl": "https://acme.mocoapp.com"}
    assert _stored(migrated_url, AUDIT) == [("connector.access_saved",)]


@pytest.mark.integration
@pytest.mark.req("REQ-089")
async def test_req089_a_failing_new_access_keeps_the_old_one_and_a_pass_replaces_it(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    old = {**BODY, "secret": "synthetic-old"}
    new = {**BODY, "secret": "synthetic-new"}
    async with _client(_app(app_engine, factories={"moco": _Factory(OK)})) as client:
        await client.post(MOCO, json=old)
    async with _client(_app(app_engine, factories={"moco": _Factory(FAIL)})) as client:
        assert (await client.post(MOCO, json=new)).json()["ok"] is False
    assert _secret(migrated_url) == "synthetic-old"
    assert _stored(migrated_url, AUDIT) == [("connector.access_saved",)]
    async with _client(_app(app_engine, factories={"moco": _Factory(OK)})) as client:
        assert (await client.post(MOCO, json=new)).json()["ok"] is True
    assert _secret(migrated_url) == "synthetic-new"
    assert _stored(migrated_url, AUDIT) == [
        ("connector.access_replaced",),
        ("connector.access_saved",),
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-089")
@pytest.mark.parametrize("padding", [" ", "\n", " \r\n", "\t "])
async def test_req089_a_padded_secret_is_trimmed_before_the_test_and_the_store(
    app_engine: AsyncEngine, migrated_url: str, padding: str
) -> None:
    factory = _Factory(OK)
    body = {**BODY, "secret": f"{padding}{API_TOKEN}{padding}"}
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        response = await client.post(MOCO, json=body)
    assert response.json()["ok"] is True
    assert factory.setups[0].credentials == {"secret": API_TOKEN}
    assert _secret(migrated_url) == API_TOKEN


@pytest.mark.integration
@pytest.mark.req("REQ-089")
@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({**BODY, "baseUrl": "example.com"}, "baseUrl"),
        ({**BODY, "baseUrl": None}, "baseUrl"),
        ({**BODY, "secret": ""}, "secret"),
        ({**BODY, "secret": "   "}, "secret"),
    ],
)
async def test_req089_a_wrong_form_is_422_names_the_field_and_runs_no_test(
    app_engine: AsyncEngine, migrated_url: str, body: dict[str, str | None], field: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        response = await client.post(MOCO, json=body)
    assert response.status_code == 422
    assert [e["field"] for e in response.json()["errors"]] == [field]
    assert factory.setups == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []


@pytest.mark.integration
@pytest.mark.req("REQ-089")
async def test_req089_jira_needs_a_site_address_and_an_email(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    body = {"baseUrl": "acme.atlassian.net", "account": "svc@example.com", "secret": API_TOKEN}
    async with _client(_app(app_engine, factories={"jira": _Factory(OK)})) as client:
        bad = await client.post(JIRA, json={**body, "account": "not-an-email"})
        good = await client.post(JIRA, json=body)
    assert [e["field"] for e in bad.json()["errors"]] == ["account"]
    assert good.json()["ok"] is True
    assert _secret(migrated_url, source="jira") == API_TOKEN


@pytest.mark.integration
@pytest.mark.req("REQ-089")
async def test_req089_a_fixed_host_source_needs_only_the_secret_and_ignores_the_address(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    body = {"secret": API_TOKEN, "baseUrl": "https://evil.example"}
    async with _client(_app(app_engine, factories={"notion": _Factory(OK)})) as client:
        response = await client.post("/api/admin/connectors/teamos/connect", json=body)
    assert response.json()["ok"] is True
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'notion'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-089")
async def test_req089_a_pass_ends_a_pause_and_keeps_other_config(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO app.connector (tenant_id, source, config)"
                " VALUES (:t, 'moco', CAST(:c AS jsonb))"
            ),
            {"t": A, "c": json.dumps({"paused": True, "areas": ["x"]})},
        )
    engine.dispose()
    async with _client(_app(app_engine, factories={"moco": _Factory(OK)})) as client:
        await client.post(MOCO, json=BODY)
    [(config,)] = _stored(migrated_url, "SELECT config::text FROM app.connector")
    assert json.loads(config) == {"areas": ["x"], "baseUrl": "https://acme.mocoapp.com"}


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_another_tenant_keeps_its_rows_and_a_non_admin_gets_403(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    owner = create_engine(migrated_url)
    with owner.begin() as conn:  # B is a live tenant here: the checklist is not under test
        conn.execute(text("UPDATE app.tenant SET status = 'live' WHERE tenant_id = :t"), {"t": B})
    owner.dispose()
    async with _client(_app(app_engine, A, factories={"moco": _Factory(OK)})) as client:
        await client.post(MOCO, json={**BODY, "secret": "synthetic-a"})
    async with _client(_app(app_engine, B, factories={"moco": _Factory(OK)})) as client:
        await client.post(MOCO, json={**BODY, "secret": "synthetic-b"})
    rows = _stored(migrated_url, "SELECT tenant_id FROM app.connector_credential ORDER BY 1")
    assert rows == [(A,), (B,)]
    assert _secret(migrated_url, A) == "synthetic-a"
    async with _client(_app(app_engine, roles=("management",))) as client:
        assert (await client.post(MOCO, json=BODY)).status_code == 403


@pytest.mark.integration
@pytest.mark.req("REQ-070")
async def test_req070_the_secret_is_in_no_response_log_or_audit_row(
    app_engine: AsyncEngine, migrated_url: str, capfd: pytest.CaptureFixture[str]
) -> None:
    async with _client(_app(app_engine, factories={"moco": _Factory(OK)})) as client:
        ok = await client.post(MOCO, json=BODY)
        bad = await client.post(MOCO, json={**BODY, "baseUrl": "example.com"})
    captured = capfd.readouterr()
    audit = _stored(migrated_url, "SELECT row_to_json(e)::text FROM app.audit_event e")
    assert API_TOKEN not in ok.text + bad.text + captured.out + captured.err + str(audit)


@pytest.mark.integration
@pytest.mark.req("REQ-002")
@pytest.mark.parametrize(
    "url", ["http://acme.mocoapp.com", "https://evil.example", "https://127.0.0.1"]
)
async def test_req002_a_base_url_outside_the_allow_list_is_422_and_nothing_is_stored(
    app_engine: AsyncEngine, migrated_url: str, url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"moco": factory})) as client:
        response = await client.post(MOCO, json={**BODY, "baseUrl": url})
    assert response.status_code == 422
    assert API_TOKEN not in response.text
    assert factory.setups == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []
    assert _stored(migrated_url, "SELECT 1 FROM app.connector WHERE source = 'moco'") == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_an_unknown_source_is_404_and_stores_nothing(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine)) as client:
        assert (
            await client.post("/api/admin/connectors/nope/connect", json=BODY)
        ).status_code == 404
        assert (
            await client.post("/api/admin/connectors/notion/connect", json=BODY)
        ).status_code == 404
    assert _stored(migrated_url, "SELECT 1 FROM app.connector_credential") == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_the_api_says_teamos_and_stores_notion(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    factory = _Factory(OK)
    async with _client(_app(app_engine, factories={"notion": factory})) as client:
        connected = await client.post(
            "/api/admin/connectors/teamos/connect", json={"secret": API_TOKEN}
        )
        listed = {c["source"]: c for c in (await client.get("/api/admin/connectors")).json()}
    assert connected.json()["ok"] is True
    assert listed["teamos"]["hasCredentials"] is True
    assert "notion" not in listed
    assert factory.setups[0].source == "notion"
    assert _secret(migrated_url, source="notion") == API_TOKEN
