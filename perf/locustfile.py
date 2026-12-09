"""Load test of AIAD: 50 users, 40 on the prebuilt dashboards and 10 in the chat (REQ-073).

Profile (default): DashboardUser (weight 4) and ChatUser (weight 1). With `-u 50` that is 40 and 10.
Contention (`PERF_SCENARIO=contention`): ContentionUser only; it sends chat messages with no
think time for every tenant and records the provider grants per tenant (REQ-081).

Env: PERF_SESSIONS_FILE (lines `tenant_label,session_cookie_value`; see perf/README.md),
PERF_OUT (prefix of the result files, default `perf/out`). The target is the Locust `--host`.
All data is synthetic. A session cookie is a secret: keep the file out of git.

Pass and fail rules are in perf/checks.py. A failed rule sets the exit code to 1.
"""

import itertools
import json
import os
import time
from collections import Counter
from contextlib import contextmanager
from http.cookiejar import DefaultCookiePolicy
from pathlib import Path
from urllib.parse import urlsplit

from locust import HttpUser, between, constant, events, task
from locust.env import Environment

from checks import (
    ERROR_RATE_LIMIT,
    SHARE_TOLERANCE,
    error_rate_verdict,
    fair_share_verdict,
    p95_verdict,
    parse_sessions,
    request_totals,
    retry_after_seconds,
)

SCENARIO = os.environ.get("PERF_SCENARIO", "profile")
SESSION_COOKIE = "__Host-aiad_session"
CSRF_COOKIE = "__Host-aiad_csrf"
LOAD_PREFIX = "REQ-071 load "  # the name of a full dashboard load in the Locust report
FAIR_SHARE = "REQ-081 chat message"

_sessions: list[tuple[str, str]] = []
_next_session = itertools.count()
# Provider grants and refusals per tenant label. Every 200 of a chat message means the first
# provider call of the turn was granted; a 429 means it was refused (REQ-081).
grants: Counter[str] = Counter()
refusals: Counter[str] = Counter()
# Tenant labels of every started user: a tenant with no grant and no refusal still counts in n.
active_tenants: set[str] = set()


def _load_sessions() -> list[tuple[str, str]]:
    path = os.environ.get("PERF_SESSIONS_FILE")
    if not path:
        raise SystemExit("PERF_SESSIONS_FILE is not set; see perf/README.md")
    pairs = parse_sessions(Path(path).read_text(encoding="utf-8"))
    if not pairs:
        raise SystemExit("PERF_SESSIONS_FILE has no session")
    return pairs


class _AiadUser(HttpUser):
    abstract = True

    def on_start(self) -> None:
        if not _sessions:
            _sessions.extend(_load_sessions())
        self.tenant, cookie = _sessions[next(_next_session) % len(_sessions)]
        active_tenants.add(self.tenant)
        # Secure `__Host-` cookies go in a manual header, so the jar must stay empty.
        self.client.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))
        parts = urlsplit(self.host)
        self.client.headers["Origin"] = f"{parts.scheme}://{parts.netloc}"
        self.client.headers["Cookie"] = f"{SESSION_COOKIE}={cookie}"
        with self.client.get("/api/auth/csrf", name="csrf", catch_response=True) as response:
            token = response.json().get("token") if response.ok else None
            if not token:
                response.failure("no CSRF token")
                raise SystemExit("session cookie rejected: GET /api/auth/csrf failed")
        self.client.headers["Cookie"] = f"{SESSION_COOKIE}={cookie}; {CSRF_COOKIE}={token}"
        self.client.headers["X-CSRF-Token"] = token


class DashboardUser(_AiadUser):
    """[REQ-071] [REQ-073] Opens the three prebuilt dashboards with the calls the app makes."""

    weight = 4 if SCENARIO == "profile" else 0
    wait_time = between(2, 5)

    @contextmanager
    def _load(self, name: str):
        """Report the whole load of one dashboard as one request (REQ-071)."""
        start = time.perf_counter()
        failure: Exception | None = None
        try:
            yield
        except Exception as error:  # noqa: BLE001  # becomes a failed request in the report
            failure = error
        events.request.fire(
            request_type="LOAD",
            name=LOAD_PREFIX + name,
            response_time=(time.perf_counter() - start) * 1000,
            response_length=0,
            exception=failure,
            context={},
        )

    def _get_json(self, path: str, name: str) -> dict | list:
        with self.client.get(path, name=name, catch_response=True) as response:
            if not response.ok:
                response.failure(f"HTTP {response.status_code}")
                raise RuntimeError(f"{name}: HTTP {response.status_code}")
            return response.json()

    def _open_dashboard(self, entry: dict) -> None:
        detail = self._get_json(f"/api/dashboards/{entry['id']}", "dashboard detail")
        items = [{"widgetId": w["id"], "query": w["spec"]["query"]} for w in detail["widgets"]]
        if not items:
            return
        with self.client.post(
            "/api/query",
            json={"items": items, "globalFilters": {}},
            name="widget query",
            catch_response=True,
        ) as response:
            if not response.ok:
                response.failure(f"HTTP {response.status_code}")
                raise RuntimeError(f"widget query: HTTP {response.status_code}")

    @task(2)
    def prebuilt_dashboards(self) -> None:
        """Management Overview and Capacity and Delivery: list, detail, one batched query."""
        listing = self._get_json("/api/dashboards", "dashboard list")
        for entry in [d for d in listing if d.get("prebuilt")]:
            with self._load(entry["title"]):
                self._open_dashboard(entry)

    @task(1)
    def client_360(self) -> None:
        """Client 360: the client list, then the page data of the first client."""
        with self._load("Client 360"):
            clients = self._get_json("/api/clients", "client list")
            if clients:
                self._get_json(f"/api/clients/{clients[0]['id']}/360", "client 360")


class ChatUser(_AiadUser):
    """[REQ-073] [REQ-072] Sends chat messages; the API calls the provider stub (no cost)."""

    weight = 1 if SCENARIO == "profile" else 0
    wait_time = between(5, 15)

    def on_start(self) -> None:
        super().on_start()
        response = self.client.post("/api/chat/sessions", name="chat session")
        self.session_id = response.json()["id"] if response.status_code == 201 else None

    def send(self, name: str) -> float:
        """Send one message and read the whole stream. Returns the seconds to wait before more."""
        if self.session_id is None:
            return 5.0
        with self.client.post(
            f"/api/chat/sessions/{self.session_id}/messages",
            json={"text": "How many hours were booked last month?"},
            name=name,
            stream=True,
            catch_response=True,
        ) as response:
            if response.status_code == 429:
                # A refusal by the fair-share limiter is the designed answer, not an error.
                refusals[self.tenant] += 1
                response.success()
                return retry_after_seconds(response.headers.get("Retry-After"))
            if response.status_code == 409:
                response.success()  # an earlier answer of this chat still runs
                return 1.0
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
                return 5.0
            grants[self.tenant] += 1
            response.content  # read the stream to its end  # noqa: B018
            return 0.0

    @task
    def ask(self) -> None:
        self.send("REQ-073 chat message")


class ContentionUser(ChatUser):
    """[REQ-081] Every tenant sends at full speed; the grants per tenant show the share."""

    weight = 50 if SCENARIO == "contention" else 0
    wait_time = constant(0)

    @task
    def ask(self) -> None:
        time.sleep(self.send(FAIR_SHARE))


@events.quitting.add_listener
def check_results(environment: Environment, **_kwargs: object) -> None:
    stats = environment.stats
    failures: list[str] = []
    p95 = {
        name[len(LOAD_PREFIX) :]: entry.get_response_time_percentile(0.95)
        for (name, method), entry in stats.entries.items()
        if method == "LOAD" and entry.num_requests
    }
    report: dict[str, object] = {"scenario": SCENARIO}
    if SCENARIO == "contention":
        shares, share_failures = fair_share_verdict(
            dict(grants), active_tenants | set(grants) | set(refusals)
        )
        failures += share_failures
        report |= {
            "grants": dict(grants),
            "refusals": dict(refusals),
            "shares": shares,
            "tolerance": SHARE_TOLERANCE,
        }
    else:
        failures += p95_verdict(p95)
        report["p95_ms"] = p95
    # The synthetic LOAD entries repeat real requests, so only the other entries count.
    num_failures, num_requests = request_totals(
        (method, entry.num_requests, entry.num_failures)
        for (_name, method), entry in stats.entries.items()
    )
    failures += error_rate_verdict(num_failures, num_requests)
    report |= {
        "requests": num_requests,
        "failures": num_failures,
        "error_rate_limit": ERROR_RATE_LIMIT,
        "verdict_failures": failures,
    }
    out = Path(os.environ.get("PERF_OUT", "perf/out") + f"-{SCENARIO}-verdict.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    print("PASS" if not failures else "FAIL: " + "; ".join(failures))
    if failures:
        environment.process_exit_code = 1
