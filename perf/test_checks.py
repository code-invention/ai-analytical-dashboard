import pytest

from checks import (
    error_rate_verdict,
    fair_share_verdict,
    p95_verdict,
    parse_sessions,
    request_totals,
    retry_after_seconds,
)


@pytest.mark.req("REQ-071")
def test_req_071_p95_below_two_seconds_passes_and_at_the_limit_fails() -> None:
    assert p95_verdict({"Overview": 1999.0, "Capacity": 800.0}) == []
    assert len(p95_verdict({"Overview": 2000.0})) == 1


@pytest.mark.req("REQ-073")
def test_req_073_error_rate_limit_and_empty_run() -> None:
    assert error_rate_verdict(0, 1000) == []
    assert error_rate_verdict(9, 1000) == []
    assert error_rate_verdict(10, 1000) != []
    assert error_rate_verdict(0, 0) != []


@pytest.mark.req("REQ-081")
def test_req_081_fair_share_floor_is_one_over_n_minus_tolerance() -> None:
    shares, failures = fair_share_verdict({"a": 34, "b": 33, "c": 33})
    assert failures == [] and shares["a"] == pytest.approx(0.34)
    _, failures = fair_share_verdict({"a": 70, "b": 20, "c": 10})
    assert len(failures) == 2  # b is below 1/3 - 0.05; c too
    assert fair_share_verdict({"a": 10})[1] != []
    assert fair_share_verdict({"a": 0, "b": 0})[1] != []


@pytest.mark.req("REQ-073")
def test_req_073_parse_sessions_skips_comments_and_rejects_bad_lines() -> None:
    assert parse_sessions("# note\n\nt1, abc \nt2,def\n") == [("t1", "abc"), ("t2", "def")]
    with pytest.raises(ValueError):
        parse_sessions("only-one-field")


@pytest.mark.req("REQ-081")
def test_req_081_retry_after_is_capped_and_defaults() -> None:
    assert retry_after_seconds("3") == 3.0
    assert retry_after_seconds("999", cap=30) == 30.0
    assert retry_after_seconds(None) == 1.0
    assert retry_after_seconds("soon") == 1.0


@pytest.mark.req("REQ-081")
def test_req_081_tenant_with_refusals_and_no_grant_fails() -> None:
    # Tenant c only got refusals: the caller lists it as active, so n is 3 and c has share 0.
    shares, failures = fair_share_verdict({"a": 50, "b": 50}, active=["a", "b", "c"])
    assert shares["c"] == 0.0
    assert len(failures) == 1 and "tenant c" in failures[0]


@pytest.mark.req("REQ-081")
def test_req_081_tenant_active_without_grant_or_refusal_fails() -> None:
    _, failures = fair_share_verdict({"a": 50, "b": 50}, active={"a", "b", "c"})
    assert any("tenant c" in line for line in failures)
    # Without the active list the starved tenant is invisible; the locustfile always passes it.
    assert fair_share_verdict({"a": 50, "b": 50})[1] == []


@pytest.mark.req("REQ-073")
def test_req_073_request_totals_ignore_synthetic_load_entries() -> None:
    entries = [("GET", 100, 1), ("POST", 50, 0), ("LOAD", 40, 1)]
    assert request_totals(entries) == (1, 150)
    assert request_totals([("LOAD", 5, 5)]) == (0, 0)
