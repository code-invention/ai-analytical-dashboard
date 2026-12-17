"""An OAuthAccess on a moved clock with no database: the shared refresh step is a scripted fake."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import pytest

from aiad.sync import oauth_tokens
from aiad.sync.oauth_tokens import OAuthAccess, StoredAccess


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def move(self, delta: timedelta) -> None:
        self.now += delta


def moved_clock_access(
    monkeypatch: pytest.MonkeyPatch,
    clock: Callable[[], datetime],
    *,
    access: str,
    expires_at: datetime,
    new_access: str,
    lifetime: timedelta,
) -> tuple[OAuthAccess, list[str]]:
    """The access and the list of tokens that were refreshed (the token the caller had)."""
    refreshed: list[str] = []

    async def fake_refresh(
        engine: Any, key: bytes, client: Any, tenant: str, refused: str, now: Any, context: Any
    ) -> StoredAccess:
        refreshed.append(refused)
        return StoredAccess(new_access, now() + lifetime)

    monkeypatch.setattr(oauth_tokens, "refresh_stored_access", fake_refresh)
    stored = {"access_token": access, "expires_at": expires_at.isoformat()}
    engine: Any = None
    client: Any = None
    return OAuthAccess(engine, b"", client, "t", stored, clock), refreshed
