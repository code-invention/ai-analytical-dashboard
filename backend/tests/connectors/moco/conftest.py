import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from aiad.connectors.moco.areas import ALL_ENTITIES
from aiad.connectors.moco.connector import MocoConnector
from aiad.sync.budget import RequestBudget
from aiad.sync.http import SourceClient
from db.conftest import migrated_url, owner_url  # noqa: F401
from sync.conftest import worker_engine  # noqa: F401
from sync.recorder import CallRecorder

BASE = "https://acme.mocoapp.com"
FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 11, 26)
# Values that must never reach raw, core or the logs (REQ-003, REQ-077); all synthetic.
NEVER_STORE = (
    "SYN-IBAN-0001",
    "SYN-IBAN-0002",
    "SYN-CC-0001",
    "1900-01-01",
    "1900-02-02",
    "1 Synthetic Street",
    "2 Synthetic Street",
    "987654321",
    "876543210",
    "SYN-ABSENCE-TYPE-sick",
    "SYN-SYMBOL",
    "SYN-ABSENCE-COMMENT",
    "SYN-DESCRIPTION-secret",
    "SYN-DESC-2",
    "SYN-CLIENT-MAIL",
    "SYN-CLIENT-PHONE",
    "SYN-CLIENT-ADDRESS",
    "SYN-CONTACT",
    "SYN-INVOICE-ADDRESS",
    "SYN-PLAN-TITLE",
    "SYN-FULL-NAME",
)
_FILES = {
    "/api/v1/users": "users",
    "/api/v1/users/employments": "employments",
    "/api/v1/schedules": "schedules",
    "/api/v1/activities": "activities",
    "/api/v1/companies": "customers",
    "/api/v1/projects": "projects",
    "/api/v1/invoices": "invoices",
    "/api/v1/projects/payment_schedules": "payment_schedules",
    "/api/v1/account/internal_hourly_rates": "internal_hourly_rates",
}


class NoWait:
    def monotonic(self) -> float:
        return 0.0

    async def sleep(self, seconds: float) -> None:
        return None


def respond(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/v1/activities/3001":
        return httpx.Response(200, json={"id": 3001, "description": "SYN-DESCRIPTION-secret"})
    if path not in _FILES:
        return httpx.Response(404)
    if request.url.params.get("page", "1") != "1":
        return httpx.Response(200, json=[])
    return httpx.Response(200, json=json.loads((FIXTURES / f"{_FILES[path]}.json").read_text()))


@pytest.fixture
def recorder() -> CallRecorder:
    return CallRecorder(respond)


@pytest.fixture
def connector(recorder: CallRecorder) -> Iterator[MocoConnector]:
    budget = RequestBudget(limit=1000, window_seconds=120, reserve=0, clock=NoWait())
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        recorder.install(router)
        client = SourceClient("moco", BASE, budget)
        yield MocoConnector(client, today=lambda: TODAY, page_size=2, areas=ALL_ENTITIES)
