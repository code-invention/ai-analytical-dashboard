"""Encrypted source credentials (REQ-002, REQ-070, ADR-009).

A credential set is a JSON object of strings, sealed with AES-256-GCM. The stored value is
`nonce || ciphertext`. The tenant and source are the associated data, so a row copied to
another tenant or source does not decrypt. No message here contains key or secret material.
"""

import base64
import binascii
import json
import os
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aiad.model.sync import ConnectorCredential

KEY_BYTES = 32
NONCE_BYTES = 12


class CredentialError(Exception):
    """Credentials cannot be sealed or opened; the message never holds a secret."""


def parse_key(value: str) -> bytes:
    """Decode CREDENTIALS_ENCRYPTION_KEY: standard base64 with padding, exactly 32 bytes."""
    try:
        key = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("CREDENTIALS_ENCRYPTION_KEY is not valid base64") from exc
    if len(key) != KEY_BYTES or base64.b64encode(key).decode("ascii") != value:
        raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be 32 bytes in standard base64")
    return key


def _aad(tenant_id: str, source: str) -> bytes:
    return f"{tenant_id}:{source}".encode()


def seal(key: bytes, tenant_id: str, source: str, values: Mapping[str, str]) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    plain = json.dumps(dict(values)).encode()
    return nonce + AESGCM(key).encrypt(nonce, plain, _aad(tenant_id, source))


def unseal(key: bytes, tenant_id: str, source: str, blob: bytes) -> dict[str, str]:
    try:
        plain = AESGCM(key).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], _aad(tenant_id, source))
        values = json.loads(plain)
    except (InvalidTag, ValueError):
        raise CredentialError("stored credentials cannot be decrypted") from None
    if not isinstance(values, dict):
        raise CredentialError("stored credentials have an unexpected shape")
    return {str(k): str(v) for k, v in values.items()}


async def save_credentials(
    session: AsyncSession,
    key: bytes,
    tenant_id: str,
    source: str,
    values: Mapping[str, str],
    kind: str = "api_key",
) -> None:
    """Store one access per source: a new save replaces the old one, whatever its kind."""
    blob = seal(key, tenant_id, source, values)
    stmt = insert(ConnectorCredential).values(
        tenant_id=tenant_id, source=source, ciphertext=blob, kind=kind
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["tenant_id", "source"],
        set_={"ciphertext": blob, "kind": kind, "updated_at": func.now()},
    )
    await session.execute(stmt)


async def load_credentials(
    session: AsyncSession, key: bytes, tenant_id: str, source: str
) -> dict[str, str] | None:
    row = await session.execute(
        select(ConnectorCredential.ciphertext).where(
            ConnectorCredential.tenant_id == tenant_id, ConnectorCredential.source == source
        )
    )
    blob = row.scalar_one_or_none()
    return None if blob is None else unseal(key, tenant_id, source, blob)
