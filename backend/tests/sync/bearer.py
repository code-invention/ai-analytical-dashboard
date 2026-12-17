"""A fake OAuth access for the source client: the tokens and the refresh calls are scripted."""


class FakeBearer:
    """`token()` gives the current token; `refresh` hands out the next one of `next_tokens`.

    Set `expiring` to make the next `token()` refresh first, as OAuthAccess does near `expires_at`.
    """

    def __init__(
        self,
        token: str,
        next_tokens: list[str],
    ) -> None:
        self._token = token
        self._next = list(next_tokens)
        self.refused: list[str] = []
        self.expiring = False

    @property
    def held(self) -> str:
        return self._token

    async def token(self) -> str:
        if self.expiring:
            self.expiring = False
            return await self.refresh(self._token)
        return self._token

    async def refresh(self, refused: str) -> str:
        self.refused.append(refused)
        self._token = self._next.pop(0)
        return self._token
