"""POST /api/webhooks/{source}/{tenantKey}: verified webhooks (AIAD-200, REQ-014, REQ-015).

The route is public and mounted only when WEBHOOKS_ENABLED is true; otherwise the path is a
plain 404. Order of checks: body size, tenant lookup, signature over the raw body, time window,
replay store, enqueue. Every verification failure answers 401 with the same body. An unknown
tenant key runs the same HMAC against a dummy secret. Nothing from the body, the signature or
the secret is logged; the source, the tenant and a result class are logged after verification.
"""

import os
import re
from datetime import datetime

import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.config import Settings
from aiad.sync import credentials, webhook_verify
from aiad.sync.queue import enqueue
from aiad.sync.webhook_fetch import KIND, dedupe_key
from aiad.tenancy.context import TenantContext, tenant_session

router = APIRouter(tags=["webhooks"])
logger = structlog.get_logger()
_TENANT_KEY = re.compile(r"[0-9a-f]{32}")
_DUMMY_SECRET = os.urandom(32)
_LOOKUP = text("SELECT tenant_id, ciphertext FROM app.webhook_lookup(:source, :key)")
_RECORD = text(
    "INSERT INTO app.webhook_delivery (tenant_id, source, delivery_id)"
    " VALUES (:tenant_id, :source, :delivery_id) ON CONFLICT DO NOTHING"
)


def _unauthorized() -> Response:
    return JSONResponse({"error": "unauthorized"}, status_code=401)


def _reject(source: str, tenant_id: str | None, reason: str) -> Response:
    """The one 401, plus a log line of fixed words (the path and headers are attacker text)."""
    logger.warning(
        "webhook_rejected",
        source=source if source in webhook_verify.SOURCES else "unknown",
        tenant_id=tenant_id,
        reason=reason,
    )
    return _unauthorized()


async def _read_body(request: Request, limit: int) -> bytes | None:
    """The raw body, or None when it is larger than the limit (stops reading at the limit)."""
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > limit):
        return None
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


async def _secret_of(
    engine: AsyncEngine, key: bytes, source: str, tenant_key: str
) -> tuple[str | None, bytes | None]:
    """(tenant, secret) for the key. (None, None) for an unknown key or source; (tenant, None)
    when the tenant has no secret or its secret does not open."""
    if source not in webhook_verify.SOURCES or not _TENANT_KEY.fullmatch(tenant_key):
        return None, None
    async with engine.connect() as conn:
        row = (await conn.execute(_LOOKUP, {"source": source, "key": tenant_key})).first()
    if row is None:
        return None, None
    if row.ciphertext is None:
        return row.tenant_id, None
    try:
        values = credentials.unseal(
            key, row.tenant_id, webhook_verify.sealing_source(source), row.ciphertext
        )
    except credentials.CredentialError:
        return row.tenant_id, None
    secret = values.get("secret", "")
    return row.tenant_id, (secret.encode() if secret else None)


async def _store(
    engine: AsyncEngine,
    tenant_id: str,
    source: str,
    delivery_id: str,
    refs: list[webhook_verify.RecordRef],
) -> bool:
    """One transaction: the replay entry and the jobs. False when the delivery was seen."""
    async with tenant_session(engine, TenantContext(tenant_id, "webhook", ())) as session:
        result = await session.execute(
            _RECORD, {"tenant_id": tenant_id, "source": source, "delivery_id": delivery_id}
        )
        if result.rowcount != 1:  # type: ignore[attr-defined]
            return False
        for ref in refs:
            await enqueue(
                session,
                tenant_id,
                KIND,
                "high",
                payload={"source": source, "entity": ref.entity, "record_id": ref.record_id},
                dedupe_key=dedupe_key(source, ref.entity, ref.record_id),
            )
    return True


@router.post("/api/webhooks/{source}/{tenant_key}")
async def receive(source: str, tenant_key: str, request: Request) -> Response:
    settings: Settings = request.app.state.settings
    engine: AsyncEngine = request.app.state.engine
    now: datetime = request.app.state.clock()
    body = await _read_body(request, settings.webhook_max_body_bytes)
    if body is None:
        return JSONResponse({"error": "payload too large"}, status_code=413)
    tenant_id, secret = await _secret_of(engine, request.app.state.webhook_key, source, tenant_key)
    uri = f"{settings.aiad_public_url.rstrip('/')}{request.url.path}"
    if request.url.query:  # HubSpot v3 signs the full URI, query string included
        uri += f"?{request.url.query}"
    headers = {name.lower(): value for name, value in request.headers.items()}
    # An unknown tenant, source or missing secret still pays for one HMAC with a dummy secret.
    matches = webhook_verify.signature_matches(
        source, secret or _DUMMY_SECRET, method="POST", uri=uri, body=body, headers=headers
    )
    if tenant_id is None or secret is None or not matches:
        reason = (
            "unknown_tenant"
            if tenant_id is None
            else "no_secret"
            if secret is None
            else "bad_signature"
        )
        return _reject(source, tenant_id, reason)
    payload = webhook_verify.parse_json(body)
    sent = webhook_verify.event_time(source, headers, payload)
    if sent is None or not webhook_verify.within_window(sent, now):
        return _reject(source, tenant_id, "bad_time")
    refs = webhook_verify.extract_records(source, payload)
    fresh = await _store(engine, tenant_id, source, webhook_verify.delivery_id(body), refs)
    result = "duplicate" if not fresh else ("queued" if refs else "no_record")
    logger.info("webhook_received", source=source, tenant_id=tenant_id, result=result)
    return JSONResponse({"status": "ok"}, status_code=200)
