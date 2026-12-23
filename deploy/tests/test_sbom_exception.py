"""Tests for the time-limited exceptions of the sbom job in ci.yml and the image scan allow-list
(ADR-017, ADR-018, AIAD-522, AIAD-525, AIAD-526)."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github/workflows/ci.yml"
ALLOWLIST = ROOT / "deploy/image-scan-allowlist.json"
BASH = shutil.which("bash")
EXPIRES = "2027-01-29"
RULE = """\
ignore:
  - vulnerability: CVE-2026-120506
    package:
      name: orjson
      version: 3.13.0
      type: python
  - vulnerability: GHSA-x24x-6cph-g679
    package:
      name: orjson
      version: 3.13.0
      type: python
"""

pytestmark = pytest.mark.skipif(BASH is None, reason="bash needed")


def extract_block():
    text = CI.read_text(encoding="utf-8")
    match = re.search(r"^( *)# sbom-exception:begin\n.*?^\1# sbom-exception:end$", text, re.S | re.M)
    assert match, "exception markers missing in ci.yml"
    indent = len(match.group(1))
    return "\n".join(line[indent:] for line in match.group(0).split("\n")) + "\n"


@pytest.fixture
def run_step(tmp_path):
    script = tmp_path / "step.sh"
    script.write_text(extract_block(), newline="\n")
    work = tmp_path / "work"
    work.mkdir()

    def run(today):
        env = {"PATH": os.environ["PATH"], "ORJSON_EXCEPTION_EXPIRES": EXPIRES, "TODAY": today}
        result = subprocess.run([BASH, str(script)], env=env, cwd=work, capture_output=True, text=True)
        return result, work / ".grype.yaml"

    return run


def test_step_writes_the_rule_for_both_ids_of_the_accepted_finding(run_step):
    result, config = run_step("2026-12-21")
    assert result.returncode == 0, result.stderr
    assert config.read_text(encoding="utf-8") == RULE
    assert "::warning::CRITICAL CVE-2026-120506 (GHSA-x24x-6cph-g679) in orjson 3.13.0 is accepted until 2027-01-29" in result.stdout


def test_step_is_valid_on_the_expiry_day(run_step):
    result, config = run_step(EXPIRES)
    assert result.returncode == 0, result.stderr
    assert config.exists()


def test_step_fails_after_the_expiry_day_and_writes_no_rule(run_step):
    result, config = run_step("2027-01-30")
    assert result.returncode == 1
    assert "::error::" in result.stdout and "ADR-018" in result.stdout
    assert not config.exists()


def test_step_replaces_a_config_from_the_tree(run_step, tmp_path):
    # A .grype.yaml in a pull request must not widen the exception.
    (tmp_path / "work" / ".grype.yaml").write_text("ignore:\n  - package:\n      type: python\n")
    result, config = run_step("2026-12-21")
    assert result.returncode == 0, result.stderr
    assert config.read_text(encoding="utf-8") == RULE


def test_step_runs_before_the_scan_and_the_scan_still_fails_on_critical():
    text = CI.read_text(encoding="utf-8")
    sbom = text.split("\n  sbom:\n", 1)[1]
    assert sbom.index("# sbom-exception:end") < sbom.index("anchore/scan-action@")
    assert "fail-build: true" in sbom and "severity-cutoff: critical" in sbom


def test_the_three_orjson_exceptions_end_on_the_same_day():
    # The audit job (AIAD-480), the sbom job and the image scan accept the finding until one date.
    dates = re.findall(r"ORJSON_EXCEPTION_EXPIRES: '(\d{4}-\d{2}-\d{2})'", CI.read_text(encoding="utf-8"))
    entries = [e for e in json.loads(ALLOWLIST.read_text(encoding="utf-8")) if e["package"] == "orjson"]
    assert dates == [EXPIRES, EXPIRES]
    assert [(e["id"], e["image"], e["expires"], e["decision"]) for e in entries] == [
        ("CVE-2026-120506", "api", EXPIRES, "ADR-018"),
        ("GHSA-x24x-6cph-g679", "api", EXPIRES, "ADR-018"),
    ]


def test_the_perl_base_entries_end_on_the_renewed_day():
    # ADR-017, Amendment 2026-12-22: the two perl-base findings, and nothing else of perl-base.
    entries = [e for e in json.loads(ALLOWLIST.read_text(encoding="utf-8")) if e["package"] == "perl-base"]
    assert [(e["id"], e["image"], e["expires"], e["decision"]) for e in entries] == [
        ("CVE-2026-151128", "api", "2027-01-29", "ADR-017"),
        ("CVE-2026-151129", "api", "2027-01-29", "ADR-017"),
    ]
