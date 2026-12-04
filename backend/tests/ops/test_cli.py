import json

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad import cli

pytestmark = pytest.mark.req("REQ-013")


def test_req013_data_status_prints_one_json_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def fake(_engine: AsyncEngine) -> dict[str, object]:
        return {"tenants": [{"tenant": "t1"}]}

    monkeypatch.setattr(cli, "get_settings", lambda: _Settings())
    monkeypatch.setattr(cli, "data_status", fake)
    monkeypatch.setattr(cli, "create_async_engine", lambda _url: _Engine())
    assert cli.main(["data-status"]) == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    assert json.loads(out) == {"tenants": [{"tenant": "t1"}]}


class _Engine:
    async def dispose(self) -> None:
        return None


class _Settings:
    def owner_database_url(self) -> str:
        return "postgresql+psycopg://unused"
