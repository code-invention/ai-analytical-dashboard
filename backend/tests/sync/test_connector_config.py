from typing import Any

import pytest

from aiad.sync.connector_config import (
    AsanaConfig,
    JiraConfig,
    MocoConfig,
    TeamOsConfig,
    parse_config,
)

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


@pytest.mark.req("REQ-098")
def test_req098_asana_accepts_workspace_and_projects_as_digit_strings() -> None:
    config = parse_config("asana", {"workspaceGid": "123", "projects": ["1", "22"]})
    assert isinstance(config, AsanaConfig)
    assert (config.workspaceGid, config.projects) == ("123", ["1", "22"])
    assert parse_config("asana", {}).projects == []


@pytest.mark.req("REQ-098")
@pytest.mark.parametrize(
    "raw",
    [
        {"workspaceGid": 123},
        {"workspaceGid": "12a"},
        {"workspaceGid": ""},
        {"workspaceGid": "12\n"},
        {"projects": "1"},
        {"projects": [1]},
        {"projects": ["1", "x"]},
        {"projects": [""]},
    ],
)
def test_req098_asana_rejects_every_other_form(raw: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="invalid asana config"):
        parse_config("asana", raw)
