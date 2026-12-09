"""Pure pass and fail rules of the load test (REQ-071, REQ-073, REQ-081).

No Locust import here, so a unit test can run these functions alone.
"""

from collections.abc import Iterable, Mapping

DASHBOARD_P95_LIMIT_MS = 2000.0  # REQ-071
ERROR_RATE_LIMIT = 0.01  # REQ-073
SYNTHETIC_METHOD = "LOAD"  # the request type of the dashboard load events in locustfile.py
SHARE_TOLERANCE = 0.05  # REQ-081: allowed gap below 1/n; the stub grants are whole requests


def parse_sessions(text: str) -> list[tuple[str, str]]:
    """Read `tenant_label,session_cookie_value` lines. Blank lines and `#` lines are skipped."""
    pairs: list[tuple[str, str]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        label, sep, cookie = line.partition(",")
        if not sep or not label.strip() or not cookie.strip():
            raise ValueError(f"line {number}: expected tenant_label,session_cookie_value")
        pairs.append((label.strip(), cookie.strip()))
    return pairs


def retry_after_seconds(header: str | None, cap: float = 30.0, default: float = 1.0) -> float:
    """Wait time after a 429: the `Retry-After` seconds, never above `cap`."""
    try:
        seconds = float(header) if header is not None else default
    except ValueError:
        seconds = default
    return min(max(seconds, 0.0), cap)


def p95_verdict(p95_ms: dict[str, float], limit_ms: float = DASHBOARD_P95_LIMIT_MS) -> list[str]:
    """Return one failure line per dashboard whose p95 is not below the limit. Empty means pass."""
    return [
        f"REQ-071: p95 of {name} is {value:.0f} ms, limit {limit_ms:.0f} ms"
        for name, value in sorted(p95_ms.items())
        if value >= limit_ms
    ]


def error_rate_verdict(failures: int, total: int, limit: float = ERROR_RATE_LIMIT) -> list[str]:
    """REQ-073: the error rate must stay under the limit. No request at all is a failure."""
    if total == 0:
        return ["REQ-073: no request was made"]
    rate = failures / total
    return [f"REQ-073: error rate {rate:.2%}, limit {limit:.0%}"] if rate >= limit else []


def request_totals(entries: Iterable[tuple[str, int, int]]) -> tuple[int, int]:
    """REQ-073: return (failures, requests) over real requests only.

    Each entry is `(method, num_requests, num_failures)`. The synthetic `LOAD` entries repeat the
    real requests of a dashboard load, so they do not count.
    """
    real = [(n, f) for method, n, f in entries if method != SYNTHETIC_METHOD]
    return sum(f for _, f in real), sum(n for n, _ in real)


def fair_share_verdict(
    grants: Mapping[str, int],
    active: Iterable[str] = (),
    tolerance: float = SHARE_TOLERANCE,
) -> tuple[dict[str, float], list[str]]:
    """REQ-081: each active tenant gets at least 1/n of the provider grants (minus the tolerance).

    `grants` maps a tenant label to its granted provider calls. `active` lists every tenant that
    took part, also one with no grant. n is the number of tenants in both, so a starved tenant
    counts in n and fails the share check. Returns the shares and the failure lines.
    """
    counts = {name: 0 for name in active} | dict(grants)
    total = sum(counts.values())
    if len(counts) < 2:
        return {}, ["REQ-081: fewer than 2 active tenants; contention was not tested"]
    if total == 0:
        return {name: 0.0 for name in counts}, ["REQ-081: no provider call was granted"]
    shares = {name: count / total for name, count in counts.items()}
    floor = 1 / len(counts) - tolerance
    failures = [
        f"REQ-081: tenant {name} got {share:.1%} of the grants, floor {floor:.1%}"
        for name, share in sorted(shares.items())
        if share < floor
    ]
    return shares, failures
