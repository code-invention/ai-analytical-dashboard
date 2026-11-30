"""Endpoints respect tenant and role isolation (REQ-053, REQ-066): POST /api/query."""

import httpx
import pytest

from db.conftest import migrated_url, owner_url  # noqa: F401
from metrics.test_curated_hours import OTHER
from metrics.test_query_api import _BODY, http_client, query_db  # noqa: F401

pytestmark = pytest.mark.integration


@pytest.mark.req("REQ-066")
async def test_req066_query_returns_only_the_signed_in_tenants_rows(
    query_db: str,  # noqa: F811
) -> None:
    async with http_client(query_db, OTHER) as client:
        response = await client.post(
            "/api/query",
            json={"items": [{"widgetId": "w", "query": {"metric": "hours"}}]},
        )

    assert response.status_code == 200
    assert response.json()["results"][0]["rows"] == [[5.0, 5.0]]  # the other tenant's own 5 h


@pytest.mark.req("REQ-053")
@pytest.mark.parametrize("roles", [("admin",), ("employee",), ()])
async def test_req053_query_needs_the_management_role(
    query_db: str,  # noqa: F811
    roles: tuple[str, ...],
) -> None:
    async with http_client(query_db, roles=roles) as client:
        response: httpx.Response = await client.post("/api/query", json=_BODY)

    assert response.status_code == 403
