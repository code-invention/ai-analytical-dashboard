from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import pytest

from aiad.agent.tools.live_lookup import UNAVAILABLE, ConnectorLiveSource, _lookup
from aiad.sync.contract import Connector
from aiad.sync.credentials import CredentialError


class FakeConnector:
    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {"kind": kind, "ref": ref}


@asynccontextmanager
async def opens(_tenant: str, _source: str) -> AsyncIterator[Connector]:
    yield FakeConnector()  # type: ignore[misc]


@asynccontextmanager
async def fails(_tenant: str, _source: str) -> AsyncIterator[Connector]:
    raise CredentialError("no credentials stored for this source")
    yield  # pragma: no cover


@pytest.mark.req("REQ-039")
async def test_req039_the_source_opens_a_connector_for_the_call() -> None:
    result = await ConnectorLiveSource(opens, "t", "jira").live_lookup("comments", "SYN-1")
    assert result == {"kind": "comments", "ref": "SYN-1"}


@pytest.mark.req("REQ-039")
async def test_req039_a_failure_to_open_gives_the_unavailable_text_and_no_exception() -> None:
    live = ConnectorLiveSource(fails, "t", "jira")
    assert await _lookup(live, "jira", "comments", "SYN-1") == UNAVAILABLE
