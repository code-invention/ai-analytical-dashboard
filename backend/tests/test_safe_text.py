"""The one check for a page text section (REQ-005, REQ-030, REQ-077)."""

import random

import pytest

from aiad.safe_text import ELLIPSIS, MAX_SECTION_LENGTH, clean_cell, clean_section


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize("value", [None, 5, "", "   ", "\n\t \n", "\x00\x07\u202e"])
def test_req077_empty_or_non_text_gives_none(value: object) -> None:
    assert clean_section(value) is None


@pytest.mark.req("REQ-077")
def test_req077_control_characters_go_and_line_breaks_stay() -> None:
    raw = "a\x00b\r\nc\u202ed\x07\te\n\n\n\n f "
    assert clean_section(raw) == "ab\ncd e\n\nf"


@pytest.mark.req("REQ-005")
def test_req005_text_at_the_limit_stays_whole() -> None:
    text = "x" * MAX_SECTION_LENGTH
    assert clean_section(text) == text


@pytest.mark.req("REQ-005")
def test_req005_text_over_the_limit_is_cut_at_a_word_boundary_with_ellipsis() -> None:
    text = " ".join(["word"] * 600)
    out = clean_section(text)
    assert out is not None and len(out) <= MAX_SECTION_LENGTH and out.endswith(ELLIPSIS)
    assert out.removesuffix(ELLIPSIS).split(" ")[-1] == "word"


@pytest.mark.req("REQ-005")
def test_req005_one_long_word_is_cut_hard_and_the_ellipsis_counts() -> None:
    out = clean_section("y" * 3000)
    assert out == "y" * (MAX_SECTION_LENGTH - 1) + ELLIPSIS


@pytest.mark.req("REQ-077")
def test_req077_the_function_is_idempotent() -> None:
    once = clean_section(" ".join(["w\x00ord"] * 800))
    assert clean_section(once) == once


@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "value",
    [
        "a\u200d\x07",
        "a\u200c\x07b\u200d\x00 c",
        "a\u200d\u200d",
        "\u200d\u200da",
        "a\u200d\u200d b",
    ],
)
def test_req077_idempotent_when_a_dropped_character_hides_a_joiner_neighbour(value: str) -> None:
    once = clean_section(value)
    assert clean_section(once) == once


@pytest.mark.req("REQ-005")
def test_req005_one_very_long_word_keeps_most_of_the_text() -> None:
    out = clean_section("short " + "z" * 3000)
    assert out is not None and len(out) == MAX_SECTION_LENGTH and out.endswith(ELLIPSIS)


@pytest.mark.req("REQ-077")
def test_req077_zero_width_joiners_stay_only_between_non_space_characters() -> None:
    zwj = chr(0x200D)
    family = "a" + zwj + "b"
    assert clean_section(family) == family
    assert clean_section("a " + zwj + "b") == "a b"
    assert clean_section(zwj + "ab" + zwj) == "ab"
    assert clean_section("a" + chr(0x202E) + "b") == "ab"  # bidi control still goes


@pytest.mark.req("REQ-005")
def test_req005_a_two_space_indent_stays_and_blank_lines_stay_empty() -> None:
    nl = chr(10)
    text = "- a" + nl + "  b" + nl + "   " + nl + "     c"
    assert clean_section(text) == "- a" + nl + "  b" + nl + nl + "  c"
    assert clean_section(clean_section(text)) == clean_section(text)


@pytest.mark.req("REQ-077")
def test_req077_random_strings_are_idempotent() -> None:
    rng = random.Random(424)  # noqa: S311 - seeded test data
    alphabet = ["a", " ", "\n", "\u200d", "\u200c", "\x07", "@"]
    for _ in range(20_000):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 8)))
        once = clean_section(text)
        assert clean_section(once) == once, repr(text)
        cell = clean_cell(text)
        assert clean_cell(cell) == cell, repr(text)
