from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_connector_config import JIRA, JIRA_BODY
from admin.test_credentials import API_TOKEN, A, B, _app, _client, _stored

ROWS = (
    "SELECT user_id, tool_name, input_summary, status FROM app.audit_event"
    " WHERE tenant_id = '{t}' AND step_type = 'admin_change' ORDER BY occurred_at, tool_name"
)
ALL_COLUMNS = "SELECT row_to_json(e)::text FROM app.audit_event e WHERE step_type = 'admin_change'"


@pytest.fixture(autouse=True)
def _clean_audit(migrated_url: str) -> Iterator[None]:
    yield
    engine = create_engine(migrated_url)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE app.audit_event DISABLE ROW LEVEL SECURITY"))
        conn.execute(text("DELETE FROM app.audit_event WHERE step_type = 'admin_change'"))
        conn.execute(text("ALTER TABLE app.audit_event ENABLE ROW LEVEL SECURITY"))
    engine.dispose()


def _rows(url: str, tenant: str = A) -> list[tuple[str, ...]]:
    return _stored(url, ROWS.format(t=tenant))


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_first_access_is_saved_then_replaced_with_one_row_each(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        assert (await client.put(f"{JIRA}/credentials", json=JIRA_BODY)).status_code == 204
        assert _rows(migrated_url) == [("u-1", "connector.access_saved", "source=jira", "ok")]
        assert (await client.put(f"{JIRA}/credentials", json=JIRA_BODY)).status_code == 204
    assert sorted(r[1] for r in _rows(migrated_url)) == [
        "connector.access_replaced",
        "connector.access_saved",
    ]
    assert _rows(migrated_url, B) == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_a_changed_selection_and_a_changed_flag_write_one_row_each(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(JIRA, json={"enabled": True, "projects": ["AIA"]})
        await client.put(JIRA, json={"enabled": True, "projects": ["AIA"]})  # no change
        await client.put(JIRA, json={"projects": ["AIA", "BEE"]})
    actions = sorted(r[1] for r in _rows(migrated_url))
    assert actions == [
        "connector.enabled_changed",
        "connector.selection_changed",
        "connector.selection_changed",
    ]


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_a_422_leaves_no_audit_row(app_engine: AsyncEngine, migrated_url: str) -> None:
    async with _client(_app(app_engine, A)) as client:
        response = await client.put(JIRA, json={"enabled": True, "projects": ["TAL"]})
    assert response.status_code == 422
    assert _rows(migrated_url) == []


@pytest.mark.integration
@pytest.mark.req("REQ-002")
@pytest.mark.req("REQ-070")
async def test_req070_no_column_of_an_audit_row_holds_the_secret(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    async with _client(_app(app_engine, A)) as client:
        await client.put(f"{JIRA}/credentials", json=JIRA_BODY)
    dumped = _stored(migrated_url, ALL_COLUMNS)
    assert dumped
    for (row,) in dumped:
        for forbidden in (API_TOKEN, JIRA_BODY["baseUrl"], JIRA_BODY["account"]):
            assert forbidden not in row
