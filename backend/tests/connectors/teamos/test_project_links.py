"""TeamOS project start date and link properties (AIAD-397, REQ-005, REQ-030, REQ-077)."""

from typing import Any

import pytest

from aiad.connectors.teamos.mapping import ALLOWLISTS, map_project
from aiad.sync.raw_writer import filter_payload

OK = "https://example.com/prd"


def _page(props: dict[str, Any]) -> dict[str, Any]:
    name = {"type": "title", "title": [{"plain_text": "Synthetic"}]}
    return {"properties": {"Name": name, **props}, "last_edited_time": "2026-11-30T10:00:00Z"}


def _links(props: dict[str, Any]) -> dict[str, Any]:
    links: dict[str, Any] = map_project(_page(props), set())["links"]
    return links


@pytest.mark.req("REQ-005")
def test_req005_all_eight_properties_are_mapped() -> None:
    props = {
        "Start Date": {"type": "date", "date": {"start": "2026-03-01T09:00:00Z"}},
        "PRD": {"type": "url", "url": OK},
        "Figma Design": {"type": "url", "url": "https://www.figma.com/file/example"},
        "GitHub Backend": {"type": "url", "url": "https://github.com/example-org/backend"},
        "GitHub Frontend": {"type": "url", "url": "https://github.com/example-org/frontend"},
        "Project Board": {"type": "url", "url": "https://example.com/board"},
        "Project Shared Folder": {"type": "url", "url": "https://example.sharepoint.com/sites/x"},
        "Teams Channel": {"type": "url", "url": "https://teams.example.com/channel"},
    }
    fields = map_project(_page(props), set())
    assert fields["start_date"] == "2026-03-01"
    assert list(fields["links"]) == [
        "prd",
        "figma",
        "githubBackend",
        "githubFrontend",
        "board",
        "sharedFolder",
        "teamsChannel",
    ]
    assert all(fields["links"].values())
    # The raw write keeps all of them (nested allowlist paths).
    kept = filter_payload(ALLOWLISTS["project"], fields)
    assert kept["links"] == fields["links"] and kept["start_date"] == "2026-03-01"


@pytest.mark.req("REQ-005")
def test_req005_the_mapper_reads_url_rich_text_and_files_properties() -> None:
    links = _links(
        {
            "PRD": {"type": "url", "url": OK},
            "Figma Design": {
                "type": "rich_text",
                "rich_text": [
                    {"plain_text": "design", "href": "https://example.com/figma"},
                    {"plain_text": "x", "href": "https://example.com/other"},
                ],
            },
            "GitHub Backend": {
                "type": "rich_text",
                "rich_text": [{"plain_text": "https://github.com/example-org/b"}],
            },
            "Project Board": {
                "type": "files",
                "files": [
                    {"type": "file", "file": {"url": "https://example.com/internal"}},
                    {"type": "external", "external": {"url": "https://example.com/board"}},
                ],
            },
        }
    )
    assert links["prd"] == OK
    assert links["figma"] == "https://example.com/figma"
    assert links["githubBackend"] == "https://github.com/example-org/b"
    assert links["board"] == "https://example.com/board"
    assert links["githubFrontend"] is None


@pytest.mark.req("REQ-005")
@pytest.mark.req("REQ-030")
@pytest.mark.parametrize(
    "value",
    [
        "javascript:alert(1)",  # noqa: S105
        "file:///x",
        "ftp://x",
        "plain text",
        "https://",
        "https:///path",
        "/relative",
        "https://example.com/" + "a" * 2048,
    ],
)
def test_req005_a_value_that_is_not_an_http_url_is_null(value: str) -> None:
    assert _links({"PRD": {"type": "url", "url": value}})["prd"] is None
    text = {"type": "rich_text", "rich_text": [{"plain_text": value}]}
    assert _links({"PRD": text})["prd"] is None


_PERSONAL = [
    "https://contoso-my.sharepoint.com/personal/jane_doe_contoso_com/Documents/x",
    "https://contoso-my.sharepoint.com/Personal/jane_doe/x",
    "https://contoso-my.sharepoint.com/:f:/g/personal/jane_doe_contoso_com/Eabc",
    "https://contoso-my.sharepoint.com/:w:/r/personal/jane_doe_contoso_com/Doc.docx",
    "https://contoso-my.sharepoint.com./personal/jane_doe/x",
    "https://CONTOSO-MY.SharePoint.com/%70ersonal/jane_doe/x",
    "https://contoso-my.sharepoint.com//personal/jane_doe/x",
    "https://contoso-my.sharepoint.com/sites/anything",
    # Forms that a browser resolves to the same personal host (backslash, encoded or Unicode dot).
    r"https://contoso-my.sharepoint.com\personal\jane_doe\x",
    "https://contoso-my.sharepoint%2Ecom/personal/jane",
    "https://contoso-my.sharepoint\u3002com/personal/jane",
    "https://contoso-my.sharepoint\uff0ecom/personal/jane",
    "https://contoso-\uff4dy.sharepoint.com/personal/jane",
]


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("url", _PERSONAL)
def test_req077_a_link_on_a_personal_onedrive_host_is_dropped_for_any_path(url: str) -> None:
    assert _links({"Project Shared Folder": {"type": "url", "url": url}})["sharedFolder"] is None
    shared = "https://example.sharepoint.com/sites/team/Shared"
    assert _links({"Project Shared Folder": {"type": "url", "url": shared}})["sharedFolder"]


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "url",
    [r"https://example.com\docs\prd", "https://exa%6Dple.com/prd", "https://ex\u00e4mple.com/prd"],
)
def test_req077_a_url_that_a_browser_can_read_as_another_host_is_dropped(url: str) -> None:
    assert _links({"PRD": {"type": "url", "url": url}})["prd"] is None
    assert _links({"PRD": {"type": "url", "url": "https://xn--exmple-cua.com/prd"}})["prd"]
    assert _links({"PRD": {"type": "url", "url": "https://example.com/a%20b?q=%2F"}})["prd"]


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "url", ["https://user:x@example.com/", "https://github.com@evil.example/", "https://u@host/"]
)
def test_req077_a_url_with_userinfo_is_dropped(url: str) -> None:
    assert _links({"PRD": {"type": "url", "url": url}})["prd"] is None


@pytest.mark.req("REQ-005")
@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/a b",
        "https://example.com/a\tb",
        "https://example.com/a\nb",
        "https://exam\x00ple.com/",
        "https://example.com/\x7f",
    ],
)
def test_req005_a_url_with_whitespace_or_control_characters_is_dropped(url: str) -> None:
    assert _links({"PRD": {"type": "url", "url": url}})["prd"] is None


@pytest.mark.req("REQ-005")
def test_req005_a_missing_or_malformed_start_date_is_null() -> None:
    assert map_project(_page({}), set())["start_date"] is None
    props = {"Start Date": {"type": "date", "date": None}}
    assert map_project(_page(props), set())["start_date"] is None
