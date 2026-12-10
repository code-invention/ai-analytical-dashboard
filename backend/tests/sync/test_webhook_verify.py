"""Pure checks of the webhook verification module (AIAD-200, REQ-014)."""

import base64
import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from aiad.sync import webhook_verify as wv

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
KEY = b"synthetic-key-" + bytes(range(8))


@pytest.mark.req("REQ-014")
def test_req014_hubspot_v3_signs_method_uri_body_and_timestamp() -> None:
    expected = base64.b64encode(
        hmac.new(KEY, b"POST" + b"https://x.test/p" + b"{}" + b"1700", hashlib.sha256).digest()
    ).decode()

    assert wv.hubspot_signature(KEY, "POST", "https://x.test/p", b"{}", "1700") == expected


@pytest.mark.req("REQ-014")
def test_req014_the_signature_depends_on_every_part_of_the_hubspot_message() -> None:
    headers = {
        wv.HUBSPOT_TIMESTAMP: "1700",
        wv.HUBSPOT_SIGNATURE: wv.hubspot_signature(KEY, "POST", "https://x.test/p", b"{}", "1700"),
    }
    call: dict[str, Any] = dict(method="POST", uri="https://x.test/p", body=b"{}", headers=headers)
    assert wv.signature_matches("hubspot", KEY, **call)
    for change in ({"method": "GET"}, {"uri": "https://x.test/q"}, {"body": b"[]"}):
        assert not wv.signature_matches("hubspot", KEY, **{**call, **change})
    assert not wv.signature_matches(
        "hubspot", KEY, **{**call, "headers": {**headers, wv.HUBSPOT_TIMESTAMP: "1701"}}
    )


@pytest.mark.req("REQ-014")
def test_req014_jira_uses_the_sha256_prefix_over_the_raw_body() -> None:
    sig = "sha256=" + hmac.new(KEY, b'{"a": 1}', hashlib.sha256).hexdigest()
    call: dict[str, Any] = dict(method="POST", uri="", headers={wv.JIRA_SIGNATURE: sig})

    assert wv.signature_matches("jira", KEY, body=b'{"a": 1}', **call)
    assert not wv.signature_matches("jira", KEY, body=b'{"a":1}', **call)
    assert not wv.signature_matches("jira", KEY, body=b"{}", method="POST", uri="", headers={})


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize(
    ("offset", "ok"),
    [
        (timedelta(minutes=-5), True),
        (timedelta(minutes=-5, seconds=-1), False),
        (timedelta(minutes=1), True),
        (timedelta(minutes=1, seconds=1), False),
    ],
)
def test_req014_the_window_is_5_minutes_back_and_1_minute_ahead(
    offset: timedelta, ok: bool
) -> None:
    assert wv.within_window(NOW + offset, NOW) is ok


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("value", [None, "abc", "-1", "1.5", True, "9" * 40, {"a": 1}])
def test_req014_an_unusable_timestamp_is_none(value: object) -> None:
    assert wv.event_time("jira", {}, {"timestamp": value}) is None
    assert wv.event_time("hubspot", {wv.HUBSPOT_TIMESTAMP: str(value)}, None) is None


@pytest.mark.req("REQ-014")
def test_req014_only_validated_record_ids_and_known_entities_are_taken() -> None:
    jira = {"issue": {"id": 7}, "sprint": {"id": "x1"}, "other": {"id": "5"}}
    hubspot = [
        {"subscriptionType": "deal.creation", "objectId": 1},
        {"subscriptionType": "deal.propertyChange", "objectId": "1"},  # duplicate
        {"subscriptionType": "contact.creation", "objectId": 2},  # never stored
        {"subscriptionType": "company.deletion", "objectId": True},
        {"subscriptionType": 5, "objectId": 3},
        "text",
    ]

    assert wv.extract_records("jira", jira) == [wv.RecordRef("issue", "7")]
    assert wv.extract_records("hubspot", hubspot) == [wv.RecordRef("deal", "1")]
    assert wv.extract_records("hubspot", {"a": 1}) == []
    assert wv.extract_records("jira", [1]) == []


@pytest.mark.req("REQ-014")
def test_req014_the_delivery_id_comes_from_the_signed_body() -> None:
    assert wv.delivery_id(b"a") == wv.delivery_id(b"a") != wv.delivery_id(b"b")
    assert len(wv.delivery_id(b"a")) == 64
