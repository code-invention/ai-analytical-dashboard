# ruff: noqa: F811
"""Review clients: look-alike groups and bulk client creation from a source (REQ-093)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from admin.test_links import (  # noqa: F401
    A,
    B,
    _app,
    _client,
    _company,
    _registry,
    _sql,
    app_engine,
    clean_rows,
)
from db.conftest import migrated_url  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.req("REQ-093")]

BASE = "/api/admin/registry/clients"


def _teamos(url: str, source_id: str, name: str, tenant: str = A) -> None:
    _sql(
        url,
        "INSERT INTO core.client (tenant_id, source, source_id, name)"
        " VALUES (:t, 'notion', :s, :n)",
        t=tenant,
        s=source_id,
        n=name,
    )


async def test_req093_look_alikes_form_one_group_and_only_the_first_is_selected(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _teamos(migrated_url, "t2", "Example-Client GmbH")
    _teamos(migrated_url, "t1", "Example Client GmbH")
    _teamos(migrated_url, "t3", "Other Client AG")
    _teamos(migrated_url, "t4", "example client gmbh.")
    async with _client(_app(app_engine)) as client:
        body = (await client.get(f"{BASE}/review", params={"source": "teamos"})).json()

    by_id = {r["sourceId"]: r for r in body["records"]}
    assert by_id["t1"]["selected"] is True
    assert by_id["t1"]["hint"] is None
    assert by_id["t2"]["selected"] is False
    assert by_id["t2"]["hint"] == {"kind": "lookalike", "name": "Example Client GmbH"}
    assert by_id["t1"]["group"] == by_id["t2"]["group"] != by_id["t3"]["group"]
    assert by_id["t3"]["selected"] is True
    assert by_id["t4"]["selected"] is False
    assert by_id["t4"]["group"] == by_id["t1"]["group"]


async def test_req093_a_record_equal_to_an_existing_client_is_not_selected(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", "11111111-1111-1111-1111-111111111111", "example client")
    _teamos(migrated_url, "t1", "Example Client AG")
    async with _client(_app(app_engine)) as client:
        body = (await client.get(f"{BASE}/review", params={"source": "teamos"})).json()

    assert body["records"][0]["selected"] is False
    assert body["records"][0]["hint"] == {"kind": "existing_client", "clientName": "example client"}


async def test_req093_hubspot_is_reviewed_and_other_sources_are_rejected(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _company(migrated_url, "h1", "Northwind Traders GmbH")
    _teamos(migrated_url, "t1", "Example Client GmbH")
    async with _client(_app(app_engine)) as client:
        hubspot = (await client.get(f"{BASE}/review", params={"source": "hubspot"})).json()
        moco = await client.get(f"{BASE}/review", params={"source": "moco"})

    assert [r["sourceId"] for r in hubspot["records"]] == ["h1"]
    assert moco.status_code == 422


@pytest.mark.req("REQ-017")
async def test_req093_creating_from_a_source_skips_records_that_cannot_be_created(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    ids = [f"t{i}" for i in range(11)]
    for i in ids:
        _teamos(migrated_url, i, f"Client {i}")
    async with _client(_app(app_engine)) as client:
        await client.post(f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["t0"]})
        _sql(migrated_url, "DELETE FROM app.job WHERE kind = 'link.suggest'")
        result = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ids}
        )

    assert result.json() == {"created": 10, "unchanged": 1}
    assert _sql(migrated_url, "SELECT count(*) FROM core.client WHERE source = 'aiad'") == [(11,)]
    assert _sql(migrated_url, "SELECT kind FROM app.job WHERE kind = 'link.suggest'") != []


async def test_req093_a_taken_name_or_unknown_record_is_unchanged(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _registry(migrated_url, "client", "11111111-1111-1111-1111-111111111111", "Taken Client")
    _teamos(migrated_url, "t1", "Taken Client")
    _teamos(migrated_url, "t2", "Free Client")
    async with _client(_app(app_engine)) as client:
        result = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["t1", "t2", "nope"]}
        )

    assert result.json() == {"created": 1, "unchanged": 2}


async def test_req093_the_body_is_validated(app_engine: AsyncEngine, migrated_url: str) -> None:
    async with _client(_app(app_engine)) as client:
        empty = await client.post(f"{BASE}/from-source", json={"source": "teamos", "sourceIds": []})
        many = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["x"] * 501}
        )
        moco = await client.post(f"{BASE}/from-source", json={"source": "moco", "sourceIds": ["x"]})

    assert (empty.status_code, many.status_code, moco.status_code) == (422, 422, 422)


@pytest.mark.req("REQ-053")
async def test_req053_a_non_admin_gets_403_and_tenant_b_sees_no_record_of_tenant_a(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _teamos(migrated_url, "t1", "Example Client GmbH")
    async with _client(_app(app_engine, roles=("management",))) as client:
        review = await client.get(f"{BASE}/review", params={"source": "teamos"})
        create = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["t1"]}
        )
    async with _client(_app(app_engine, tenant=B)) as client:
        other = (await client.get(f"{BASE}/review", params={"source": "teamos"})).json()
        stolen = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["t1"]}
        )

    assert (review.status_code, create.status_code) == (403, 403)
    assert other == {"records": []}
    assert stolen.json() == {"created": 0, "unchanged": 1}
    assert (
        _sql(
            migrated_url,
            "SELECT 1 FROM app.job WHERE kind = 'link.suggest' AND tenant_id = :t",
            t=B,
        )
        == []
    )


async def test_req093_duplicate_source_ids_count_as_unchanged(
    app_engine: AsyncEngine, migrated_url: str
) -> None:
    _teamos(migrated_url, "t1", "Example Client GmbH")
    async with _client(_app(app_engine)) as client:
        result = await client.post(
            f"{BASE}/from-source", json={"source": "teamos", "sourceIds": ["t1", "t1", "t1"]}
        )

    assert result.json() == {"created": 1, "unchanged": 2}
