from typing import Any

import pytest

from aiad.sync.connector_config import JiraConfig, MocoConfig, TeamOsConfig, parse_config

pytestmark = pytest.mark.req("REQ-010")


def test_req010_jira_defaults() -> None:
    config = parse_config("jira", {})
    assert isinstance(config, JiraConfig)
    assert config.projects == []
    assert config.sprintField == "customfield_10020"


@pytest.mark.parametrize("raw", [{"projects": "ABC"}, {"projects": [1]}, {"sprintField": 5}])
def test_req001_jira_bad_shape_raises(raw: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="invalid jira config"):
        parse_config("jira", raw)


def test_req010_jira_drops_tal() -> None:
    config = parse_config("jira", {"projects": ["ABC", "TAL", " tal "]})
    assert isinstance(config, JiraConfig)
    assert config.projects == ["ABC"]


def test_req010_teamos_ids_optional_and_typed() -> None:
    config = parse_config("notion", {"projectsDatabaseId": "a" * 32})
    assert isinstance(config, TeamOsConfig)
    assert config.clientsDatabaseId is None
    assert config.clientProperty == "Client"
    assert parse_config("notion", {"clientProperty": "Kunde"}).clientProperty == "Kunde"
    with pytest.raises(ValueError, match="clientsDatabaseId"):
        parse_config("notion", {"clientsDatabaseId": 7})


def test_req010_moco_delegates_areas() -> None:
    config = parse_config("moco", {"baseUrl": "https://x.mocoapp.com"})
    assert isinstance(config, MocoConfig)
    assert "user" in config.areas
    with pytest.raises(ValueError):
        parse_config("moco", {"areas": {"nope": True}})


def test_req010_unknown_source_raises() -> None:
    with pytest.raises(ValueError):
        parse_config("hubspot", {})
