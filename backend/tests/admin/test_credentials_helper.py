import json

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.credentials_helper import seed_credentials
from admin.test_credentials import API_TOKEN, KEY, A, B, _stored
from aiad.sync.credentials import parse_key, unseal

AUDIT = "SELECT count(*) FROM app.audit_event WHERE step_type = 'admin_change'"


@pytest.mark.integration
@pytest.mark.req("REQ-070")
async def test_req070_a_seeded_credential_decrypts_with_the_test_key_and_writes_no_audit_row(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await seed_credentials(app_engine, A, "notion", {"secret": API_TOKEN})
    rows = _stored(migrated_url, "SELECT ciphertext FROM app.connector_credential")
    assert len(rows) == 1
    assert unseal(parse_key(KEY), A, "notion", bytes(rows[0][0])) == {"secret": API_TOKEN}
    assert _stored(migrated_url, AUDIT) == [(0,)]


@pytest.mark.integration
@pytest.mark.req("REQ-002")
async def test_req002_a_seeded_moco_credential_has_its_base_url_in_the_connector_config(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    await seed_credentials(app_engine, B, "moco", {"secret": API_TOKEN}, "https://acme.mocoapp.com")
    await seed_credentials(
        app_engine, B, "moco", {"secret": "synthetic-two"}, "https://acme.mocoapp.com"
    )
    config = _stored(migrated_url, "SELECT config::text FROM app.connector WHERE source = 'moco'")
    assert [json.loads(c) for (c,) in config] == [{"baseUrl": "https://acme.mocoapp.com"}]
    assert _stored(migrated_url, "SELECT count(*) FROM app.connector_credential") == [(1,)]
