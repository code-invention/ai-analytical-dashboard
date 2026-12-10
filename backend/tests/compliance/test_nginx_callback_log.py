"""The web access log must not hold the OAuth `code` and `state` (AIAD-384, REQ-070, ADR-009)."""

import re
from pathlib import Path

import pytest

CONF = (Path(__file__).resolve().parents[3] / "frontend" / "nginx.conf").read_text(encoding="utf-8")
CALLBACK = "/api/admin/connectors/teamos/oauth/callback"


def _block(opening: str) -> str:
    start = CONF.index(opening)
    depth, i = 0, CONF.index("{", start)
    for j in range(i, len(CONF)):
        depth += {"{": 1, "}": -1}.get(CONF[j], 0)
        if depth == 0:
            return CONF[i : j + 1]
    raise AssertionError("unbalanced braces")


@pytest.mark.req("REQ-070")
def test_req070_the_callback_location_logs_the_path_without_the_query_string() -> None:
    location = _block(f"location = {CALLBACK}")
    used = re.search(r"access_log\s+\S+\s+(\w+);", location)
    assert used, "the callback location needs its own access_log"
    log_format = re.search(rf"log_format\s+{used.group(1)}\s+([^;]+);", CONF)
    assert log_format
    assert "$uri" in log_format.group(1)
    for variable in ("$request", "$request_uri", "$args", "$query_string", "$http_referer"):
        assert not re.search(rf"\{variable}\b", log_format.group(1)), variable
    assert re.search(r"error_log\s+\S+\s+crit;", location)


@pytest.mark.req("REQ-070")
@pytest.mark.req("REQ-068")
def test_req068_the_callback_location_sets_one_no_referrer_policy_and_the_other_headers() -> None:
    location = _block(f"location = {CALLBACK}")
    assert "proxy_hide_header Referrer-Policy;" in location
    assert 'add_header Referrer-Policy "no-referrer" always;' in location
    for header in (
        "Content-Security-Policy",
        "Strict-Transport-Security",
        "X-Content-Type-Options",
    ):
        assert f"add_header {header} " in location
    assert "proxy_pass $api;" in location
