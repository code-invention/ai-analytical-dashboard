"""A real chat turn with a live lookup: only the provider and the connector are fake (AIAD-304)."""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import create_engine, text

from agent.test_compose import Scripted
from aiad.agent import compose
from aiad.agent.tools.live_lookup import UNAVAILABLE
from aiad.ai_provider import ChatChunk, ToolCall, Usage
from api.test_chat import _create, cap_rows, parse  # noqa: F401
from api.test_chat_wiring import _wipe, configured, running  # noqa: F401
from api.test_dashboards import T, db  # noqa: F401
from db.conftest import migrated_url, owner_url  # noqa: F401

pytestmark = pytest.mark.integration

SECRET = "synthetic-lookup-secret-42"  # noqa: S105
CALL = ToolCall("c1", "live_lookup_jira", '{"kind": "comments", "issue_key": "SYN-1"}')
USAGE = ChatChunk(usage=Usage(5, 3, Decimal("0.0001")))


class FakeConnector:
    async def live_lookup(self, kind: str, ref: str) -> Mapping[str, Any]:
        return {"comment": SECRET}


def provider() -> Scripted:
    return Scripted((ChatChunk(tool_calls=(CALL,)), USAGE), (ChatChunk(text="Done."), USAGE))


def fake_opener(monkeypatch: pytest.MonkeyPatch, *, fails: bool) -> list[tuple[str, str]]:
    opened: list[tuple[str, str]] = []

    @asynccontextmanager
    async def open_it(tenant: str, source: str) -> AsyncIterator[Any]:
        opened.append((tenant, source))
        if fails:
            raise RuntimeError("https://secret.example.test/token")
        yield FakeConnector()

    monkeypatch.setattr(compose, "make_agent_open_connector", lambda *_: lambda _context: open_it)
    return opened


def tool_texts(fake: Scripted) -> list[str]:
    """The content of every tool message the model got in its second call."""
    return [str(m["content"]) for m in fake.calls[1][0] if m.get("role") == "tool"]


def stored_hits(db: str, marker: str) -> tuple[int, int]:  # noqa: F811
    """(rows holding the marker, checkpoint rows) of the whole checkpoint schema."""
    owner = create_engine(db)
    with owner.begin() as conn:
        hits = 0
        for table, column in (
            ("checkpoints", "convert_to(checkpoint::text, 'UTF8')"),
            ("checkpoint_blobs", "blob"),
            ("checkpoint_writes", "blob"),
        ):
            sql = (  # noqa: S608
                f"SELECT count(*) FROM agent.{table}"
                f" WHERE position(convert_to(:m, 'UTF8') in {column}) > 0"
            )
            hits += conn.execute(text(sql), {"m": marker}).scalar_one()
        rows = conn.execute(text("SELECT count(*) FROM agent.checkpoints")).scalar_one()
    owner.dispose()
    return hits, rows


@pytest.mark.req("REQ-039")
@pytest.mark.req("REQ-040")
async def test_req039_req040_a_live_lookup_answers_and_the_checkpoint_keeps_no_result(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened = fake_opener(monkeypatch, fails=False)
    fake = provider()
    async with running(db, configured(), monkeypatch, fake) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    names = [name for name, _ in parse(response.text)]
    assert names[-1] == "done"
    assert "error" not in names
    assert opened == [(T, "jira")]
    assert any(SECRET in t for t in tool_texts(fake))  # the model of the turn read the result
    hits, rows = stored_hits(db, SECRET)
    assert rows > 0
    assert hits == 0


@pytest.mark.req("REQ-039")
async def test_req039_a_failing_source_gives_the_unavailable_text_and_the_turn_ends_with_done(
    db: str,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_opener(monkeypatch, fails=True)
    fake = provider()
    async with running(db, configured(), monkeypatch, fake) as http:
        sid = await _create(http)
        response = await http.post(f"/api/chat/sessions/{sid}/messages", json={"text": "Hi"})

    names = [name for name, _ in parse(response.text)]
    assert names[-1] == "done"
    assert "error" not in names
    assert any(UNAVAILABLE in t for t in tool_texts(fake))
    assert "secret.example.test" not in response.text
