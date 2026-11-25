"""Call recorder for source-client tests: records every request, fails on any write method."""

from collections.abc import Callable, Collection

import httpx
import respx


class WriteMethodError(AssertionError):
    """A test sent PUT, PATCH, DELETE or a POST outside the allow-list."""


class CallRecorder:
    def __init__(
        self,
        responder: Callable[[httpx.Request], httpx.Response],
        *,
        allowed_posts: Collection[str] = (),
    ) -> None:
        self.calls: list[httpx.Request] = []
        self._responder = responder
        self._allowed_posts = frozenset(allowed_posts)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        is_read = request.method == "GET" or (
            request.method == "POST" and request.url.path in self._allowed_posts
        )
        if not is_read:
            raise WriteMethodError(f"{request.method} {request.url.path} is a write call")
        return self._responder(request)

    def install(self, router: respx.MockRouter) -> None:
        router.route().mock(side_effect=self)
