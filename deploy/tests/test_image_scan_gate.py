"""Tests for the image scan gate that deploy-dev.yml and promote-staging.yml share (AIAD-278)."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = [ROOT / ".github/workflows/deploy-dev.yml", ROOT / ".github/workflows/promote-staging.yml"]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
BASH = shutil.which("bash")
TODAY = "2026-12-10"

pytestmark = pytest.mark.skipif(
    BASH is None or shutil.which("jq") is None, reason="bash and jq needed"
)


def extract_block(workflow):
    text = workflow.read_text(encoding="utf-8")
    match = re.search(r"^( *)# image-scan-gate:begin\n.*?^\1# image-scan-gate:end$", text, re.S | re.M)
    assert match, f"gate markers missing in {workflow.name}"
    indent = len(match.group(1))
    return "\n".join(line[indent:] for line in match.group(0).split("\n")) + "\n"


def entry(**overrides):
    base = {
        "id": "CVE-2026-0000",
        "package": "brotli-libs",
        "image": "web",
        "expires": "2026-12-18",
        "decision": "ADR-016",
    }
    return {**base, **overrides}


@pytest.fixture
def run_gate(tmp_path):
    script = tmp_path / "gate.sh"
    script.write_text(extract_block(WORKFLOWS[0]), newline="\n")

    def run(allowlist, web="report-clean.json", api="report-clean.json", today=TODAY):
        path = tmp_path / "allowlist.json"
        if allowlist is not None:
            path.write_text(allowlist if isinstance(allowlist, str) else json.dumps(allowlist))
        env = {
            "PATH": os.environ["PATH"],
            "ALLOWLIST": str(path),
            "REPORT_WEB": str(FIXTURES / web),
            "REPORT_API": str(FIXTURES / api),
            "TODAY": today,
        }
        return subprocess.run([BASH, str(script)], env=env, capture_output=True, text=True)

    return run


def test_both_workflows_carry_the_same_block():
    assert extract_block(WORKFLOWS[0]) == extract_block(WORKFLOWS[1])


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_deploy_needs_scan_and_scan_uses_digests(workflow):
    text = workflow.read_text(encoding="utf-8")
    assert re.search(r"^  deploy:\n(?:.*\n)*?    needs: \[[^\]]*\bscan\b[^\]]*\]", text, re.M)
    assert "/web@${{ needs.build.outputs.web_digest }}" in text
    assert "/api@${{ needs.build.outputs.api_digest }}" in text


def test_uncovered_critical_fails_and_names_it(run_gate):
    result = run_gate([], web="report-critical.json")
    assert result.returncode != 0
    assert "::error::CRITICAL CVE-2026-0000 in package brotli-libs of image web" in result.stdout


def test_entry_for_other_image_does_not_cover(run_gate):
    result = run_gate([entry(image="api")], web="report-critical.json")
    assert result.returncode != 0


def test_entry_for_other_package_does_not_cover(run_gate):
    result = run_gate([entry(package="zlib")], web="report-critical.json")
    assert result.returncode != 0


def test_expired_entry_fails_without_a_match(run_gate):
    result = run_gate([entry(expires="2026-12-09")])
    assert result.returncode != 0
    assert "expired" in result.stdout


def test_entry_is_valid_on_its_expiry_day(run_gate):
    result = run_gate([entry(expires=TODAY)], web="report-critical.json")
    assert result.returncode == 0


def test_covered_critical_passes_with_a_warning(run_gate):
    result = run_gate([entry()], web="report-critical.json")
    assert result.returncode == 0
    assert "::warning::CRITICAL CVE-2026-0000" in result.stdout
    assert "2026-12-18" in result.stdout


def test_high_only_report_passes(run_gate):
    result = run_gate([])
    assert result.returncode == 0
    assert "::error::" not in result.stdout


def test_critical_in_api_report_fails(run_gate):
    result = run_gate([entry()], api="report-other-critical.json")
    assert result.returncode != 0
    assert "image api" in result.stdout


@pytest.mark.parametrize(
    "allowlist",
    [
        None,
        "not json",
        {"id": "CVE-2026-0000"},
        [entry(expires="18.12.2026")],
        [entry(expires="2026-02-30")],
        [entry(expires="2026-13-01")],
        [entry(expires="2027-02-29")],
        [{k: v for k, v in entry().items() if k != "decision"}],
        [entry(id="")],
        ["CVE-2026-0000"],
    ],
    ids=["missing", "not-json", "not-array", "bad-format", "bad-date", "bad-month", "bad-leap-day", "missing-field", "empty-id", "string-entry"],
)
def test_malformed_allowlist_fails(run_gate, allowlist):
    assert run_gate(allowlist).returncode != 0


@pytest.mark.parametrize("report", ["missing.json", "report-invalid.json"])
def test_missing_or_invalid_report_fails(run_gate, report):
    assert run_gate([], web=report).returncode != 0


def scan_job(workflow):
    text = workflow.read_text(encoding="utf-8")
    return text[text.index("\n  scan:\n") : text.index("\n  deploy:\n")]


def test_leap_day_is_a_valid_expiry(run_gate):
    assert run_gate([entry(expires="2028-02-29")]).returncode == 0


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda w: w.name)
def test_scan_job_checks_out_only_the_allowlist(workflow):
    job = scan_job(workflow)
    assert "sparse-checkout: deploy/image-scan-allowlist.json" in job
    assert "sparse-checkout-cone-mode: false" in job


def test_dev_scan_job_has_its_own_concurrency_group():
    job = scan_job(WORKFLOWS[0])
    assert "group: deploy-dev-scan" in job
    assert "cancel-in-progress: false" in job
