from types import MappingProxyType
from typing import Any

import pytest

from aiad.sync.contract import Connector, ConnectorDescription
from aiad.sync.raw_writer import filter_payload, payload_hash
from sync.fake import ALLOWLIST, FakeConnector


@pytest.mark.req("REQ-001")
def test_req001_fake_connector_satisfies_the_contract() -> None:
    assert isinstance(FakeConnector("fake"), Connector)


@pytest.mark.req("REQ-001")
async def test_req001_backfill_pages_end_with_no_next_cursor() -> None:
    connector = FakeConnector("fake")
    pages = [page async for page in connector.backfill(None)]
    assert [p.next_cursor for p in pages] == ["page-2", None]
    resumed = [page async for page in connector.backfill("page-2")]
    assert [p.next_cursor for p in resumed] == [None]


@pytest.mark.req("REQ-001")
async def test_req001_reconcile_and_live_lookup_return_data() -> None:
    connector = FakeConnector("fake")
    assert (await connector.check_access()).ok is True
    assert (await connector.reconcile())["issue"] == {"SYN-1", "SYN-2"}
    assert await connector.live_lookup("issue", "SYN-1") == {"kind": "issue", "ref": "SYN-1"}


@pytest.mark.req("REQ-001")
@pytest.mark.parametrize(("source", "entities"), [("", {"issue": ALLOWLIST}), ("fake", {})])
def test_req001_description_needs_source_and_entity(source: str, entities: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="source name"):
        ConnectorDescription(source, entities)


@pytest.mark.req("REQ-077")
def test_req077_filter_drops_fields_outside_allowlist() -> None:
    payload = {"key": "SYN-1", "iban": "XX00", "salary": 1}
    assert filter_payload(ALLOWLIST, payload) == {"key": "SYN-1"}


@pytest.mark.req("REQ-001")
def test_req001_hash_ignores_key_order() -> None:
    assert payload_hash({"a": 1, "b": 2}) == payload_hash({"b": 2, "a": 1})
    assert payload_hash({"a": 1}) != payload_hash({"a": 2})


@pytest.mark.req("REQ-077")
def test_req077_dotted_path_keeps_only_the_listed_nested_field() -> None:
    payload = {"fields": {"summary": "Synthetic", "reporter": {"email": "a@example.invalid"}}}
    allowed = frozenset({"fields.summary"})
    assert filter_payload(allowed, payload) == {"fields": {"summary": "Synthetic"}}


@pytest.mark.req("REQ-077")
def test_req077_object_value_is_dropped_even_when_its_key_is_listed() -> None:
    payload = {"fields": {"summary": "x", "iban": "XX00"}, "tags": ["a", "b"], "items": [{"k": 1}]}
    allowed = frozenset({"fields", "tags", "items", "missing.path", "tags.deeper"})
    assert filter_payload(allowed, payload) == {"tags": ["a", "b"]}


@pytest.mark.req("REQ-077")
def test_req077_tuple_and_mapping_values_follow_the_list_and_object_rules() -> None:
    payload = {"tags": ("a", "b"), "pairs": ({"k": 1},), "obj": MappingProxyType({"k": 1})}
    allowed = frozenset({"tags", "pairs", "obj", "obj.k"})
    assert filter_payload(allowed, payload) == {"tags": ("a", "b"), "obj": {"k": 1}}
