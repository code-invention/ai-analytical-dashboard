"""Read the `file` part of a multipart body as a stream, without spooling the whole body.

The framework parser would store the full body before the route runs, so the size limit could
not act while the bytes arrive. This reader hands the file bytes on as they come.
"""

from collections.abc import AsyncIterator

from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header
from starlette.requests import Request

from aiad.uploads.storage import TooLargeError

__all__ = ["BadMultipartError", "FilePartReader", "boundary_of"]


class BadMultipartError(Exception):
    """The body is not valid multipart/form-data, or has no single `file` part."""


def boundary_of(content_type: str) -> bytes | None:
    kind, params = parse_options_header(content_type)
    boundary = params.get(b"boundary")
    return boundary if kind == b"multipart/form-data" and boundary else None


class FilePartReader:
    def __init__(self, request: Request, boundary: bytes, body_cap: int) -> None:
        self.client_name: str | None = None
        self._request = request
        self._body_cap = body_cap
        self._ready: list[bytes] = []
        self._header = b""
        self._value = b""
        self._headers: dict[bytes, bytes] = {}
        self._in_file = False
        self._files = 0
        self._parser = MultipartParser(
            boundary,
            {
                "on_part_begin": self._part_begin,
                "on_header_field": self._header_field,
                "on_header_value": self._header_value,
                "on_header_end": self._header_end,
                "on_headers_finished": self._headers_finished,
                "on_part_data": self._part_data,
            },
        )

    def _part_begin(self) -> None:
        self._headers, self._header, self._value, self._in_file = {}, b"", b"", False

    def _header_field(self, data: bytes, start: int, end: int) -> None:
        self._header += data[start:end]

    def _header_value(self, data: bytes, start: int, end: int) -> None:
        self._value += data[start:end]

    def _header_end(self) -> None:
        self._headers[self._header.lower()] = self._value
        self._header, self._value = b"", b""

    def _headers_finished(self) -> None:
        _, params = parse_options_header(self._headers.get(b"content-disposition", b""))
        if params.get(b"name") == b"file" and b"filename" in params:
            self._files += 1
            if self._files > 1:
                raise BadMultipartError("Send exactly one file.")
            self._in_file = True
            self.client_name = params[b"filename"].decode("utf-8", errors="replace")

    def _part_data(self, data: bytes, start: int, end: int) -> None:
        if self._in_file:
            self._ready.append(data[start:end])

    async def chunks(self) -> AsyncIterator[bytes]:
        """The bytes of the file part; TooLargeError when the whole body passes the cap."""
        total = 0
        try:
            async for chunk in self._request.stream():
                total += len(chunk)
                if total > self._body_cap:
                    raise TooLargeError
                self._parser.write(chunk)
                while self._ready:
                    yield self._ready.pop(0)
            self._parser.finalize()
        except MultipartParseError as error:
            raise BadMultipartError("The request body is not valid multipart data.") from error
        if self._files != 1:
            raise BadMultipartError("Send the file in a form field named 'file'.")
