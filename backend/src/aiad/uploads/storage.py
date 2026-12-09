"""Store an upload in the tenant folder of the uploads volume (REQ-046).

The stored name is made by the server. The client file name never reaches a path. The size
limit counts the bytes that arrive, not the Content-Length header.
"""

import re
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import anyio

_TENANT = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
_STORAGE_NAME = re.compile(r"[0-9a-f]{32}\.(csv|xlsx)")
_NAME_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class TooLargeError(Exception):
    """The upload went over the byte limit while it was read."""


def tenant_dir(upload_dir: str, tenant_id: str) -> Path:
    if not _TENANT.fullmatch(tenant_id):
        raise ValueError("invalid tenant id for a storage path")
    return Path(upload_dir) / tenant_id


def stored_path(upload_dir: str, tenant_id: str, storage_name: str) -> Path:
    """The file path of a stored upload; refuses any name the server did not make."""
    if not _STORAGE_NAME.fullmatch(storage_name):
        raise ValueError("invalid storage name")
    return tenant_dir(upload_dir, tenant_id) / storage_name


def display_name(client_name: str | None) -> str:
    """The client name for display only: last path part, no control characters, 255 chars."""
    base = re.split(r"[\\/]", client_name or "")[-1]
    return _NAME_CONTROL.sub("", base).strip()[:255] or "upload"


def new_storage_name() -> str:
    return uuid.uuid4().hex


async def write_limited(chunks: AsyncIterator[bytes], target: Path, limit: int) -> int:
    """Write the chunks to `target` and return the size; stop with TooLargeError over `limit`."""
    size = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        async with await anyio.open_file(target, "xb") as out:
            async for chunk in chunks:
                size += len(chunk)
                if size > limit:
                    raise TooLargeError
                await out.write(chunk)
    except BaseException:
        await anyio.Path(target).unlink(missing_ok=True)
        raise
    return size
