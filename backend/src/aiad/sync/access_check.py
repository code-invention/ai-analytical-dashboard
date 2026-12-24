"""Access check shared by the connectors (REQ-090, REQ-002, REQ-067).

A connector lists one read probe per entity type it syncs. `run_probes` sends them in order and
stops at the first failure. The result holds a failure class, never a status code, a request
detail or a secret; the plain-language text lives in `aiad.admin.access_messages`.

A refused read (403) can list the permissions that the source asks for (Asana: "The following
scopes must be present ..."). The result keeps these names and no other text of the answer: a
failed run stores its error class only (REQ-077), so the test is where an Admin sees the cause
(AIAD-539).
"""

import re
import socket
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import httpx

from aiad.sync.http import RateLimitedError

FailureClass = Literal[
    "access_rejected",
    "permission_missing",
    "address_not_found",
    "rate_limited",
    "unreachable",
    "timeout",
    "not_a_database",
    "access_ended",
]


# A permission name as a source lists it: `name:read`, `name:write` or `name:delete`. It stands
# alone: next to it is the start or the end of the text, white space, a quote, a comma, a
# semicolon or a bracket, and a full stop can end its sentence. So a part of an address, of an
# e-mail address, of a path, of a `key=value` pair or of a longer word does not count.
_SCOPE = re.compile(
    r"(?<![^\s\"'`,;(\[{])[a-z][a-z_]{1,40}:(?:read|write|delete)"
    r"(?=$|[\s\"'`,;)\]}]|\.(?:$|[\s\"'`]))"
)
MAX_SCOPES = 5
_ANSWER_LIMIT = 2000  # a permission name starts in the first characters of a refusal
_MARGIN = 64  # more than one name and the characters that the pattern reads after it
_MAX_VALUES = 200  # values of a JSON answer that are looked at


@dataclass(frozen=True)
class AccessCheck:
    """`entity` names the failed entity type; `readable` holds the ones that passed.

    `scopes` holds the permission names that a refused read lists, and nothing else of it.
    """

    ok: bool
    failure_class: FailureClass | None
    entity: str | None
    readable: tuple[str, ...]
    scopes: tuple[str, ...] = ()


class NotTestedError(Exception):
    """A probe has nothing to read yet; the entity is neither passed nor failed."""


class NotADatabaseError(Exception):
    """A probe found that a configured database ID is a page (TeamOS)."""


Probe = Callable[[], Awaitable[httpx.Response]]


def _failed(
    failure_class: FailureClass,
    entity: str | None,
    readable: list[str],
    scopes: tuple[str, ...] = (),
) -> AccessCheck:
    return AccessCheck(False, failure_class, entity, tuple(readable), scopes)


def _answer_text(response: httpx.Response) -> str:
    """The text values of a JSON answer in their order, else the plain text.

    A value comes without its JSON escapes, so a quote next to a name is a quote. A key is no
    value: it names a field, not a permission that the source asks for.
    """
    try:
        pending: list[object] = [response.json()]
    except (ValueError, RecursionError):
        return response.text
    texts: list[str] = []
    for _ in range(_MAX_VALUES):
        if not pending:
            break
        value = pending.pop()
        if isinstance(value, str):
            texts.append(value)
        elif isinstance(value, dict):
            pending.extend(reversed(list(value.values())))
        elif isinstance(value, list):
            pending.extend(reversed(value))
    return " ".join(texts)


def listed_scopes(response: httpx.Response) -> tuple[str, ...]:
    """The permission names in the answer of a refused read: each one once, five at most."""
    # The text is cut after the margin, so a word that crosses the limit is read whole.
    text = _answer_text(response)[: _ANSWER_LIMIT + _MARGIN]
    names = [m.group() for m in _SCOPE.finditer(text) if m.start() < _ANSWER_LIMIT]
    return tuple(dict.fromkeys(names))[:MAX_SCOPES]


def _is_dns_failure(exc: BaseException | None) -> bool:
    while exc is not None:
        if isinstance(exc, socket.gaierror):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


def _status_class(status: int, first: bool) -> FailureClass | None:
    if 200 <= status < 300:
        return None
    # A redirect is no read: the client does not follow it.
    if 300 <= status < 400:
        return "address_not_found" if first else "unreachable"
    if status == 401:
        return "access_rejected"
    if status == 429:
        return "rate_limited"
    if status >= 500:
        return "unreachable"
    if status == 403:
        return "permission_missing"
    if status == 404:
        # On the first request the base address is wrong; later the access cannot read it.
        return "address_not_found" if first else "permission_missing"
    # Any other 4xx means the source did not answer as expected, not that access is missing.
    return "unreachable"


async def run_probes(probes: Sequence[tuple[str, Probe]]) -> AccessCheck:
    readable: list[str] = []
    for index, (entity, probe) in enumerate(probes):
        try:
            response = await probe()
        except NotTestedError:
            continue
        except NotADatabaseError:
            return _failed("not_a_database", entity, readable)
        except RateLimitedError:
            return _failed("rate_limited", None, readable)
        except httpx.TimeoutException:
            return _failed("timeout", None, readable)
        except httpx.TransportError as exc:
            dns = _is_dns_failure(exc)
            return _failed("address_not_found" if dns else "unreachable", None, readable)
        failure = _status_class(response.status_code, first=index == 0)
        if failure is not None:
            named = entity if failure in ("permission_missing", "not_a_database") else None
            scopes = listed_scopes(response) if response.status_code == 403 else ()
            return _failed(failure, named, readable, scopes)
        readable.append(entity)
    return AccessCheck(True, None, None, tuple(readable))
