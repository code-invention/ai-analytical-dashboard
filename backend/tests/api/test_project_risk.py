"""GET /api/projects/at-risk and GET/PUT /api/settings/risk-thresholds (REQ-032, Jira rules)."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine

from aiad.auth.csrf import CSRF_COOKIE, CSRF_HEADER, issue_token
from aiad.auth.session import SESSION_COOKIE, SessionInfo, hash_session_id
from aiad.config import Settings
from aiad.main import create_app
from db.conftest import migrated_url, owner_url  # noqa: F401  (database fixtures)
from isolation.support import role_url

pytestmark = pytest.mark.integration

_SECRET = "test-only-session-secret"  # noqa: S105
_TOKEN = issue_token(_SECRET, hash_session_id("synthetic"))
_TENANT = "futurebrains"
_OTHER = "ew-tec"
RISK = "/api/projects/at-risk"
LIMITS = "/api/settings/risk-thresholds"


def _id(number: int) -> str:
    return f"00000000-0000-0000-0000-{number:012d}"


# P1: 3 of 6 open issues overdue (50%); its last closed sprint completed 3 of 4 (75%); an older
# closed sprint completed 0 of 2 and must not count. P2: 4 of 24 open issues overdue (16.7%);
# last closed sprint completed 6 of 10 (60%). P3 has no issue. P4 has an empty closed sprint.
# P5 is in the other tenant: its 1 open issue is overdue (100%).
_SEED = """
INSERT INTO core.project (id, tenant_id, source, source_id, name) VALUES
  ('{p1}', :t, 'jira', 'p1', 'Project Alpha'), ('{p2}', :t, 'jira', 'p2', 'Project Beta'),
  ('{p3}', :t, 'jira', 'p3', 'Project Gamma'), ('{p4}', :t, 'jira', 'p4', 'Project Delta'),
  ('{p5}', :o, 'jira', 'p5', 'Project Other');
INSERT INTO core.sprint (id, tenant_id, source, source_id, project_id, name, state, start_date,
  end_date) VALUES
  ('{s1}', :t, 'jira', 's1', '{p1}', 'S1', 'closed', '2025-11-01', '2025-11-14'),
  ('{s2}', :t, 'jira', 's2', '{p1}', 'S2', 'closed', '2026-01-01', '2026-01-14'),
  ('{s3}', :t, 'jira', 's3', '{p1}', 'S3', 'active', '2026-01-15', '2999-01-01'),
  ('{s4}', :t, 'jira', 's4', '{p2}', 'S4', 'closed', '2026-01-01', '2026-01-14'),
  ('{s5}', :t, 'jira', 's5', '{p4}', 'S5', 'closed', '2026-01-01', '2026-01-14'),
  ('{s6}', :o, 'jira', 's6', '{p5}', 'S6', 'future', '2026-01-01', '2026-01-14')
"""
# Issues are generated per project and sprint by the seeded fixture.
_ISSUES = [
    # (project, sprint, count, resolved)
    ("p1", "s1", 2, 0),  # older closed sprint: 0 of 2 resolved, both open and overdue
    ("p1", "s2", 4, 3),  # last closed sprint: 3 of 4 resolved; the open one is overdue
    ("p1", "s3", 3, 0),  # active sprint, not ended: open, not overdue
    ("p2", "s4", 10, 6),  # last closed: 6 of 10; its 4 open issues are overdue
    ("p2", None, 20, 0),  # open issues without a sprint: never overdue
    ("p5", "s6", 1, 0),  # other tenant: 1 of 1 overdue
]
_CLEAN = ("core.issue", "core.sprint", "core.project")


def _app(roles: tuple[str, ...], tenant: str, **kwargs: Any) -> Any:
    async def lookup(_: bytes) -> SessionInfo:
        return SessionInfo(tenant, "u-1", roles)

    settings = Settings(
        aiad_env="dev",
        session_secret=SecretStr(_SECRET),
        entra_redirect_uri="http://test/api/auth/callback",
    )
    return create_app(settings, session_lookup=lookup, **kwargs)


def _http(app: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE: "synthetic", CSRF_COOKIE: _TOKEN},
        headers={"Origin": "http://test", CSRF_HEADER: _TOKEN},
    )


@pytest.fixture
def seeded(migrated_url: str) -> Iterator[str]:  # noqa: F811
    engine = create_engine(migrated_url)
    ids = {f"p{n}": _id(n) for n in range(1, 6)} | {f"s{n}": _id(100 + n) for n in range(1, 7)}

    def clean() -> None:
        with engine.begin() as conn:
            for table in _CLEAN:
                conn.execute(text(f"DELETE FROM {table}"))  # noqa: S608
            conn.execute(text("DELETE FROM app.risk_threshold"))
            conn.execute(text("DELETE FROM app.audit_event WHERE step_type = 'admin_change'"))

    clean()
    with engine.begin() as conn:
        statements = [s for s in _SEED.format(**ids).split(";") if s.strip()]
        for statement in statements:
            conn.execute(text(statement), {"t": _TENANT, "o": _OTHER})
        for project, sprint, count, resolved in _ISSUES:
            tenant = _OTHER if project == "p5" else _TENANT
            conn.execute(
                text(
                    "INSERT INTO core.issue (tenant_id, source, source_id, project_id, sprint_id,"
                    " issue_key, status, created_at, resolved_at)"
                    " SELECT :t, 'jira', :p || :s || g, :pid, :sid, :p || '-' || g, 'x',"
                    " '2025-10-01', CASE WHEN g <= :r THEN now() END FROM generate_series(1, :n) g"
                ),
                {
                    "t": tenant,
                    "p": project,
                    "s": sprint or "none",
                    "pid": ids[project],
                    "sid": ids[sprint] if sprint else None,
                    "r": resolved,
                    "n": count,
                },
            )
    yield migrated_url
    clean()
    engine.dispose()


@pytest.fixture
async def manager(seeded: str) -> AsyncIterator[httpx.AsyncClient]:
    engine = create_async_engine(role_url(seeded, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    async with _http(_app(("management",), _TENANT, engine=engine)) as http:
        yield http
    await engine.dispose()


def _rules(body: dict[str, Any]) -> dict[str, list[str]]:
    return {p["projectName"]: [r["rule"] for r in p["rules"]] for p in body["projects"]}


@pytest.mark.req("REQ-032")
async def test_req032_default_thresholds_flag_overdue_above_20_percent_with_the_rule_text(
    manager: httpx.AsyncClient,
) -> None:
    body = (await manager.get(RISK)).json()

    assert _rules(body) == {
        "Project Alpha": ["overdue_issues"],
        "Project Beta": ["sprint_completion"],
    }
    alpha = body["projects"][0]
    assert alpha["projectId"] == _id(1)
    assert alpha["rules"] == [
        {
            "rule": "overdue_issues",
            "text": "More than 20% of the open issues are overdue (50%: 3 of 6).",
            "measuredPercent": 50.0,
            "thresholdPercent": 20.0,
        }
    ]
    beta = body["projects"][1]["rules"][0]
    assert beta["text"] == (
        "The last closed sprint completed less than 70% of its issues (60%: 6 of 10)."
    )
    assert (beta["measuredPercent"], beta["thresholdPercent"]) == (60.0, 70.0)


@pytest.mark.req("REQ-032")
async def test_req032_projects_without_issues_or_a_closed_sprint_are_not_flagged(
    manager: httpx.AsyncClient,
) -> None:
    names = {p["projectName"] for p in (await manager.get(RISK)).json()["projects"]}

    assert names.isdisjoint({"Project Gamma", "Project Delta", "Project Other"})


@pytest.mark.req("REQ-032")
async def test_req032_a_changed_threshold_applies_to_the_next_evaluation(
    manager: httpx.AsyncClient,
) -> None:
    assert (await manager.get(LIMITS)).json() == {
        "overdueSharePercent": 20.0,
        "sprintCompletionPercent": 70.0,
    }

    put = await manager.put(
        LIMITS, json={"overdueSharePercent": 10, "sprintCompletionPercent": 55.5}
    )

    assert put.status_code == 200
    assert put.json() == {"overdueSharePercent": 10.0, "sprintCompletionPercent": 55.5}
    assert (await manager.get(LIMITS)).json() == put.json()
    body = (await manager.get(RISK)).json()
    # Beta: 16.7% overdue is now above 10%; 60% completion is no longer below 55.5%.
    assert _rules(body) == {"Project Alpha": ["overdue_issues"], "Project Beta": ["overdue_issues"]}
    assert body["projects"][0]["rules"][0]["text"].startswith("More than 10% of")


@pytest.mark.req("REQ-032")
async def test_req032_a_change_writes_an_audit_entry_with_the_old_and_new_values(
    manager: httpx.AsyncClient, seeded: str
) -> None:
    await manager.put(LIMITS, json={"overdueSharePercent": 30, "sprintCompletionPercent": 70})
    await manager.put(LIMITS, json={"overdueSharePercent": 35, "sprintCompletionPercent": 60})

    with create_engine(seeded).connect() as conn:
        rows = conn.execute(
            text(
                "SELECT tool_name, input_summary FROM app.audit_event"
                " WHERE step_type = 'admin_change' ORDER BY occurred_at"
            )
        ).all()
    assert [r[0] for r in rows] == ["settings.risk_thresholds_changed"] * 2
    assert rows[0][1] == ("overdueSharePercent 20 -> 30; sprintCompletionPercent 70 -> 70")
    assert rows[1][1] == ("overdueSharePercent 30 -> 35; sprintCompletionPercent 70 -> 60")


@pytest.mark.req("REQ-032")
@pytest.mark.parametrize(
    "bad",
    [
        {"overdueSharePercent": 0, "sprintCompletionPercent": 70},
        {"overdueSharePercent": 20, "sprintCompletionPercent": 100.5},
        {"overdueSharePercent": 20.123, "sprintCompletionPercent": 70},
        {"overdueSharePercent": 20},
        {"overdueSharePercent": 20, "sprintCompletionPercent": 70, "extra": 1},
        {"overdueSharePercent": "NaN", "sprintCompletionPercent": 70},
    ],
)
async def test_req032_an_invalid_threshold_body_gets_422_and_changes_nothing(
    manager: httpx.AsyncClient, bad: dict[str, object]
) -> None:
    assert (await manager.put(LIMITS, json=bad)).status_code == 422
    assert (await manager.get(LIMITS)).json()["overdueSharePercent"] == 20.0


@pytest.mark.req("REQ-032")
@pytest.mark.parametrize(("method", "path"), [("GET", RISK), ("GET", LIMITS), ("PUT", LIMITS)])
async def test_req032_an_admin_without_management_gets_403(
    seeded: str, method: str, path: str
) -> None:
    engine = create_async_engine(role_url(seeded, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    async with _http(_app(("admin",), _TENANT, engine=engine)) as http:
        body = {"overdueSharePercent": 25, "sprintCompletionPercent": 70}
        response = await http.request(method, path, json=body if method == "PUT" else None)
    await engine.dispose()

    assert response.status_code == 403


@pytest.mark.req("REQ-032")
async def test_req032_another_tenant_sees_and_changes_only_its_own_thresholds(
    manager: httpx.AsyncClient, seeded: str
) -> None:
    await manager.put(LIMITS, json={"overdueSharePercent": 5, "sprintCompletionPercent": 90})
    engine = create_async_engine(role_url(seeded, "aiad_app", "AIAD_APP_DB_PASSWORD"))
    async with _http(_app(("management",), _OTHER, engine=engine)) as other:
        before = (await other.get(LIMITS)).json()
        risk = (await other.get(RISK)).json()
        await other.put(LIMITS, json={"overdueSharePercent": 50, "sprintCompletionPercent": 50})
    await engine.dispose()

    assert before == {"overdueSharePercent": 20.0, "sprintCompletionPercent": 70.0}
    assert _rules(risk) == {"Project Other": ["overdue_issues"]}
    assert (await manager.get(LIMITS)).json() == {
        "overdueSharePercent": 5.0,
        "sprintCompletionPercent": 90.0,
    }
