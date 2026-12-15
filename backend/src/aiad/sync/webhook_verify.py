"""Verification of source webhooks (REQ-014, ADR-007): signatures, time window, record IDs.

Nothing here reads the database or logs. The caller passes the RAW body bytes; the signature
is checked before any JSON parsing. A payload is never trusted: only the record type and ID are
taken from it, after validation, and the worker fetches the current record from the source.

Jira follows the "secure admin webhooks" scheme of Atlassian: `X-Hub-Signature: sha256=<hex>`,
HMAC-SHA256 of the raw body with the webhook secret. It has no timestamp header, so the time
window uses the `timestamp` field (milliseconds) of the signed body. HubSpot follows the v3
request signature: base64 of HMAC-SHA256 over method + URI + body + timestamp, with the
millisecond timestamp of `X-HubSpot-Request-Timestamp`.
"""

import base64
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

SOURCES = frozenset({"jira", "hubspot"})
MAX_AGE = timedelta(minutes=5)
MAX_FUTURE = timedelta(minutes=1)
MAX_RECORDS = 100
HUBSPOT_SIGNATURE = "x-hubspot-signature-v3"
HUBSPOT_TIMESTAMP = "x-hubspot-request-timestamp"
JIRA_SIGNATURE = "x-hub-signature"
_DIGITS = re.compile(r"[0-9]{1,20}")
_HUBSPOT_ENTITIES = frozenset({"company", "deal"})


@dataclass(frozen=True)
class RecordRef:
    entity: str
    record_id: str


def sealing_source(source: str) -> str:
    """Source label in the AAD of the sealed secret: apart from the connector credentials."""
    return f"webhook:{source}"


def _mac(secret: bytes, message: bytes) -> bytes:
    return hmac.new(secret, message, hashlib.sha256).digest()


def hubspot_signature(secret: bytes, method: str, uri: str, body: bytes, timestamp: str) -> str:
    message = method.encode() + uri.encode() + body + timestamp.encode()
    return base64.b64encode(_mac(secret, message)).decode("ascii")


def jira_signature(secret: bytes, body: bytes) -> str:
    return "sha256=" + _mac(secret, body).hex()


def signature_matches(
    source: str,
    secret: bytes,
    *,
    method: str,
    uri: str,
    body: bytes,
    headers: Mapping[str, str],
) -> bool:
    """Compare the expected and the received signature in constant time.

    A missing header compares as an empty value, so the work is the same in every case.
    """
    if source == "hubspot":
        expected = hubspot_signature(secret, method, uri, body, headers.get(HUBSPOT_TIMESTAMP, ""))
        received = headers.get(HUBSPOT_SIGNATURE, "")
    else:
        expected = jira_signature(secret, body)
        received = headers.get(JIRA_SIGNATURE, "")
    return hmac.compare_digest(expected.encode(), received.encode("utf-8", "replace"))


def _millis(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int | str):
        return None
    text = str(value)
    return int(text) if _DIGITS.fullmatch(text) else None


def parse_json(body: bytes) -> Any | None:
    try:
        return json.loads(body)
    except ValueError:
        return None


def event_time(source: str, headers: Mapping[str, str], payload: Any) -> datetime | None:
    """The signed timestamp of the request, or None when it is missing or not a number."""
    if source == "hubspot":
        millis = _millis(headers.get(HUBSPOT_TIMESTAMP))
    else:
        millis = _millis(payload.get("timestamp")) if isinstance(payload, dict) else None
    if millis is None:
        return None
    try:
        return datetime.fromtimestamp(millis / 1000, UTC)
    except (OverflowError, OSError, ValueError):
        return None


def within_window(sent: datetime, now: datetime) -> bool:
    """Older than 5 minutes or more than 1 minute in the future is refused."""
    return now - MAX_AGE <= sent <= now + MAX_FUTURE


def delivery_id(body: bytes) -> str:
    """Replay key: the digest of the signed body. Headers are unsigned, so a header ID could be
    changed by a replaying attacker; the body cannot."""
    return hashlib.sha256(body).hexdigest()


def _record_id(value: object) -> str | None:
    if isinstance(value, bool) or not isinstance(value, int | str):
        return None
    text = str(value)
    return text if _DIGITS.fullmatch(text) else None


def extract_records(source: str, payload: Any) -> list[RecordRef]:
    """Distinct (entity, record ID) pairs of a verified payload; anything else is dropped."""
    found: dict[RecordRef, None] = {}
    if source == "jira" and isinstance(payload, dict):
        for entity in ("issue", "sprint"):
            node = payload.get(entity)
            record_id = _record_id(node.get("id")) if isinstance(node, dict) else None
            if record_id:
                found[RecordRef(entity, record_id)] = None
    elif source == "hubspot" and isinstance(payload, list):
        for event in payload[:MAX_RECORDS]:
            if not isinstance(event, dict):
                continue
            kind = event.get("subscriptionType")
            entity = kind.split(".", 1)[0] if isinstance(kind, str) else ""
            record_id = _record_id(event.get("objectId"))
            if entity in _HUBSPOT_ENTITIES and record_id:
                found[RecordRef(entity, record_id)] = None
    return list(found)
