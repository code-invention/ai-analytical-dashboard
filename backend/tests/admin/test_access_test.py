"""The test endpoint: the 20 s limit and the log entry (REQ-090, REQ-070). No database needed."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import structlog

from aiad.admin import connectors
from aiad.admin.connectors import test_connector as run_connector_test
from aiad.sync.access_check import AccessCheck, run_probes
from aiad.sync.contract import Connector
from aiad.sync.factories import ConnectorSetup
from aiad.sync.http import InvalidBaseUrlError
from sync.fake import FakeConnector

SECRET = "synthetic-secret-0002"  # noqa: S105
SOURCE_ID = "synthetic-id-77031"


class _Slow(FakeConnector):
    async def check_access(self) -> AccessCheck:
        await asyncio.sleep(5)
        return AccessCheck(True, None, None, ())


class _Leaky(FakeConnector):
    async def check_access(self) -> AccessCheck:
        raise RuntimeError(f"request failed with key {SECRET}")


async def _call(connector: Connector, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    @asynccontextmanager
    async def factory(_setup: ConnectorSetup) -> AsyncIterator[Connector]:
        yield connector

    async def setup(*_args: Any, **_kwargs: Any) -> Any:
        return factory, None

    monkeypatch.setattr("aiad.admin.connectors._connector_setup", setup)
    request: Any = SimpleNamespace(url=SimpleNamespace(path="/api/admin/connectors/moco/test"))
    response: Any = await run_connector_test("moco", request, SimpleNamespace(tenant_id="t"))  # type: ignore[arg-type]
    body: dict[str, Any] = json.loads(response.body)
    return body


@pytest.mark.req("REQ-090")
async def test_req090_a_test_that_outlasts_the_limit_answers_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(connectors, "TEST_TIMEOUT_SECONDS", 0.1)
    body = await _call(_Slow("moco"), monkeypatch)
    assert body["failureClass"] == "timeout"
    assert body["ok"] is False
    assert body["message"] == "MOCO did not answer in time. Try again in a few minutes."


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-070")
async def test_req070_the_log_and_the_answer_hold_no_secret_and_no_status_code(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    structlog.reset_defaults()
    body = await _call(_Leaky("moco"), monkeypatch)
    ok = await _call(FakeConnector("moco"), monkeypatch)
    captured = capfd.readouterr()
    assert body["failureClass"] == "unreachable"
    assert ok["ok"] is True
    assert "connector_test" in captured.out + captured.err
    assert SECRET not in json.dumps(body) + captured.out + captured.err


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-067")
async def test_req067_a_stored_address_that_the_ssrf_guard_refuses_is_address_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @asynccontextmanager
    async def factory(_setup: ConnectorSetup) -> AsyncIterator[Connector]:
        raise InvalidBaseUrlError("host is not allowed for moco")
        yield FakeConnector("moco")

    async def setup(*_args: Any, **_kwargs: Any) -> Any:
        return factory, None

    monkeypatch.setattr("aiad.admin.connectors._connector_setup", setup)
    request: Any = SimpleNamespace(url=SimpleNamespace(path="/x"))
    response: Any = await run_connector_test("moco", request, SimpleNamespace(tenant_id="t"))  # type: ignore[arg-type]
    assert json.loads(response.body)["failureClass"] == "address_not_found"


class _Forbidden(FakeConnector):
    async def check_access(self) -> AccessCheck:
        async def probe() -> httpx.Response:
            return httpx.Response(403, json={"id": SOURCE_ID, "key": SECRET})

        return await run_probes([("time entries", probe)])


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-070")
async def test_req070_a_403_logs_the_class_and_no_id_no_secret_no_status_code(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    structlog.reset_defaults()
    body = await _call(_Forbidden("moco"), monkeypatch)
    captured = capfd.readouterr()
    output = captured.out + captured.err
    assert body["failureClass"] == "permission_missing"
    assert "permission_missing" in output
    for text in (SOURCE_ID, SECRET, "403"):
        assert text not in output
        assert text not in json.dumps(body)


class _Scoped(FakeConnector):
    async def check_access(self) -> AccessCheck:
        async def probe() -> httpx.Response:
            message = f"The following scopes must be present: users:read ({SOURCE_ID} {SECRET})"
            return httpx.Response(403, json={"errors": [{"message": message}]})

        return await run_probes([("tasks", probe)])


@pytest.mark.req("REQ-090")
@pytest.mark.req("REQ-070")
async def test_req090_the_answer_names_the_listed_permission_and_keeps_its_shape(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    structlog.reset_defaults()
    body = await _call(_Scoped("moco"), monkeypatch)
    captured = capfd.readouterr()
    output = captured.out + captured.err
    # AIAD-539: the names are in the message only; the result shape of the API does not change.
    assert set(body) == {"ok", "failureClass", "entity", "message", "readable"}
    assert (body["failureClass"], body["entity"]) == ("permission_missing", "tasks")
    assert body["message"] == (
        "The key works, but it cannot read tasks. "
        "MOCO asks for the permission users:read. Contact IT Operations."
    )
    # The log entry of a test holds the source and the failure class only.
    for text in (SOURCE_ID, SECRET, "403", "users:read"):
        assert text not in output
    for text in (SOURCE_ID, SECRET, "403"):
        assert text not in json.dumps(body)


@pytest.mark.req("REQ-070")
async def test_req070_one_connector_test_event_per_test_with_the_error_class(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    structlog.reset_defaults()
    await _call(_Leaky("moco"), monkeypatch)
    output = capfd.readouterr()
    lines = [ln for ln in (output.out + output.err).splitlines() if "connector_test" in ln]
    assert len(lines) == 1
    assert "RuntimeError" in lines[0]
    assert SECRET not in lines[0]
