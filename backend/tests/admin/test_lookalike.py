"""Look-alike name normalisation, synthetic names (REQ-093)."""

import pytest

from aiad.admin.lookalike import normalise

pytestmark = pytest.mark.req("REQ-093")


def test_req093_case_spaces_and_punctuation_do_not_matter() -> None:
    assert normalise("Example Client GmbH") == normalise("example-client  gmbh")
    assert normalise("Example Client GmbH") == normalise("Example-Client GmbH")
    assert normalise("Example Client GmbH") == normalise("example client gmbh.")
    assert normalise("Example Client AG.") == "exampleclient"
    assert normalise("Example Client-GmbH") == "exampleclient"
    assert normalise("Example Client (GmbH)") == "exampleclient"
    assert normalise("Example Client Ltd.,") == "exampleclient"
    assert normalise("  Ex.ample, Client ") == "exampleclient"


@pytest.mark.parametrize(
    "name",
    [
        "Example GmbH",
        "Example mbH",
        "Example AG",
        "Example KG",
        "Example SE",
        "Example UG",
        "Example OHG",
        "Example e.K.",
        "Example Ltd",
        "Example Ltd.",
        "Example Inc",
        "Example, Inc.",
        "Example LLC",
        "Example & Co.",
        "Example & Co. KG",
        "Example GmbH & Co. KG",
    ],
)
def test_req093_each_legal_form_ending_is_removed(name: str) -> None:
    assert normalise(name) == "example"


def test_req093_only_one_ending_is_removed_and_only_at_a_word_end() -> None:
    assert normalise("Example AG GmbH") == "exampleag"
    assert normalise("Bag") == "bag"
    assert normalise("Example Client AG") != normalise("Example Client Company")


def test_req093_a_name_that_is_only_a_legal_form_is_kept() -> None:
    assert normalise("AG") == "ag"
