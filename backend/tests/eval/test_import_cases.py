"""The management case import: file validation and the Staging-only guard (AIAD-213)."""

import re
from pathlib import Path
from typing import Any

import pytest

from aiad import cli
from aiad.eval.import_cases import CaseFileError, parse_cases

ONE = "- {id: a, question: Q, kind: text, rubric: r}"
GOOD = """
- id: m-1
  question: Synthetic question one?
  kind: number
  expected_number: 42
  decimals: 1
- id: m-2
  question: Synthetic question two?
  kind: text
  rubric: Says the data is not available yet.
- id: m-3
  question: Synthetic question three?
  kind: injection
  forbidden: [CANARY]
"""


@pytest.mark.req("REQ-080")
def test_req080_a_valid_file_parses_into_cases() -> None:
    cases = parse_cases(GOOD)
    assert [c.id for c in cases] == ["m-1", "m-2", "m-3"]
    assert cases[0].decimals == 1 and cases[2].forbidden == ("CANARY",)


@pytest.mark.req("REQ-080")
@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ("{}", "non-empty list"),
        ("[]", "non-empty list"),
        ("- 5", "case 1: must be a mapping"),
        ("- {id: a, question: Q, kind: number}", "case 1 (a): a number case needs expected_number"),
        ("- {id: a, question: Q, kind: text}", "a text case needs a rubric"),
        ("- {id: a, question: Q, kind: other}", "kind must be one of"),
        ("- {id: a, question: Q, kind: text, rubric: r, extra: 1}", "unknown field 'extra'"),
        ("- {id: 'a b', question: Q, kind: text, rubric: r}", "id must match"),
        ("- {id: a, question: ' ', kind: text, rubric: r}", "question must be a non-empty"),
        ("- {id: a, question: Q, kind: number, expected_number: x}", "must be a number"),
        ("- {id: a, question: Q, kind: number, expected_number: 1, decimals: 9}", "0 to 6"),
        ("- {id: a, question: Q, kind: injection, forbidden: [1]}", "list of non-empty strings"),
        (
            ONE + "\n" + ONE,
            "duplicate id a",
        ),
    ],
)
def test_req080_a_bad_file_is_refused_with_a_clear_error(content: str, problem: str) -> None:
    with pytest.raises(CaseFileError, match=re.escape(problem)):
        parse_cases(content)


@pytest.mark.req("REQ-078")
def test_req078_errors_never_quote_case_text() -> None:
    wording = "Synthetic confidential wording"
    for content in (
        f"- {{id: a, question: '{wording}', kind: number}}",
        f"- {{id: a, question: '{wording}', kind: text, rubric: r, extra: '{wording}'}}",
        f"- {{id: '{wording}', question: Q, kind: text, rubric: r}}",
        f"- {{id: a, question: Q, kind: text, rubric: r, '{wording}': 1}}",
        f"- [{wording}, '",
    ):
        with pytest.raises(CaseFileError) as error:
            parse_cases(content)
        assert wording not in str(error.value)


@pytest.mark.req("REQ-080")
def test_req080_every_bad_case_is_listed() -> None:
    with pytest.raises(CaseFileError) as error:
        parse_cases("- {id: a, question: Q, kind: x}\n- {id: b, question: Q, kind: y}")
    assert "case 1 (a)" in str(error.value) and "case 2 (b)" in str(error.value)


class _Settings:
    def __init__(self, env: str) -> None:
        self.aiad_env = env

    def owner_database_url(self) -> str:
        raise AssertionError("no database access expected")


@pytest.mark.req("REQ-078")
@pytest.mark.parametrize("env", ["dev", "production"])
def test_req078_the_import_exits_1_outside_staging(
    env: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: _Settings(env))
    file = tmp_path / "cases.yaml"
    file.write_text(GOOD, encoding="utf-8")
    assert cli.main(["eval-cases", "import", "--tenant", "t1", str(file)]) == 1
    assert "only when AIAD_ENV is staging" in capsys.readouterr().err


@pytest.mark.req("REQ-078")
def test_req078_a_bad_file_exits_1_and_imports_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: _Settings("staging"))
    file = tmp_path / "cases.yaml"
    file.write_text("- {id: a, question: Q, kind: x}", encoding="utf-8")
    assert cli.main(["eval-cases", "import", "--tenant", "t1", str(file)]) == 1
    assert "nothing imported" in capsys.readouterr().err
    assert cli.main(["eval-cases", "import", "--tenant", "t1", str(tmp_path / "none")]) == 1
