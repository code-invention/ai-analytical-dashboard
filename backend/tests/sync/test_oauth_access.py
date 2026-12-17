"""OAuthAccess decides when a token is refreshed; the stored refresh is replaced by a fake."""

from datetime import UTC, datetime, timedelta
from typing import Any, cast

import pytest

from aiad.sync import oauth_tokens
from aiad.sync.oauth_tokens import OAuthAccess, StoredAccess

T0 = datetime(2030, 1, 1, tzinfo=UTC)
OLD, NEW = "-".join(("test", "old")), "-".join(("test", "new"))


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def refreshes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    async def fake(*args: Any) -> StoredAccess:
        calls.append(args[4])
        return StoredAccess(NEW, T0 + timedelta(hours=1))

    monkeypatch.setattr(oauth_tokens, "refresh_stored_access", fake)
    return calls


def _access(clock: Clock, stored: dict[str, str]) -> OAuthAccess:
    return OAuthAccess(cast(Any, None), b"", cast(Any, None), "t", stored, clock)


@pytest.mark.req("REQ-097")
async def test_req097_a_token_within_5_minutes_of_expiry_is_refreshed_first(
    refreshes: list[str],
) -> None:
    clock = Clock()
    expires = (T0 + timedelta(minutes=6)).isoformat()
    access = _access(clock, {"access_token": OLD, "expires_at": expires})
    assert await access.token() == OLD
    clock.now = T0 + timedelta(minutes=1, seconds=1)
    assert await access.token() == NEW
    assert refreshes == [OLD]
    # The new expiry is one hour away: no second refresh.
    assert await access.token() == NEW
    assert refreshes == [OLD]


@pytest.mark.req("REQ-099")
async def test_req099_an_access_can_refresh_again_in_the_same_run(refreshes: list[str]) -> None:
    clock = Clock()
    access = _access(clock, {"access_token": OLD, "expires_at": T0.isoformat()})
    assert await access.token() == NEW
    clock.now = T0 + timedelta(minutes=56)
    await access.token()
    assert refreshes == [OLD, NEW]


@pytest.mark.req("REQ-096")
async def test_req096_an_access_without_expires_at_refreshes_on_a_401_only(
    refreshes: list[str],
) -> None:
    clock = Clock()
    access = _access(clock, {"access_token": OLD})
    clock.now = T0 + timedelta(days=400)
    assert await access.token() == OLD
    assert refreshes == []
    assert await access.refresh(OLD) == NEW
    assert refreshes == [OLD]


@pytest.mark.req("REQ-096")
async def test_req096_a_broken_expires_at_is_treated_as_none(refreshes: list[str]) -> None:
    access = _access(Clock(), {"access_token": OLD, "expires_at": "not a date"})
    assert await access.token() == OLD
    assert refreshes == []
