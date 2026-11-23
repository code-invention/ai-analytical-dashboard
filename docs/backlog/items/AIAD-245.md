---
key: AIAD-245
type: task
title: "Close the remaining log redaction gaps from the PR #46 review"
status: done
parent: AIAD-82
labels:
  - backend
  - risk:high
  - sprint-1
estimate: S
pr: https://github.com/code-invention/ai-analytical-dashboard/pull/56
---
## Goal
The log filter in `backend/src/aiad/logging.py` drops all personal data, also in edge cases. The fourth review of PR #46 (AIAD-121) found four minor gaps. The Tech Lead merged PR #46 and moved the gaps to this item (REQ-070, REQ-077).

Brief: [docs/tasks/AIAD-245.md](../../tasks/AIAD-245.md) · Requirements: REQ-070, REQ-077 · Sprint: 1 · Branch: `fix/AIAD-245-log-redaction-gaps`

## Areas likely touched
- `backend/src/aiad/logging.py`
- `backend/tests/test_logging.py`
- `backend/README.md` (Logging section)

## Acceptance checks
- Given an engine with `echo=True` and `logging_name="probe"`, when it runs a query with an email parameter, then the email is not on stdout or stderr. Possible fix: make `sqlalchemy.log._add_default_handler` a no-op, or set `hide_parameters=True`.
- Given an engine with `echo_pool="debug"` and `poolclass=StaticPool`, when it runs a query, then every stdout line is JSON from the filter. (Pool loggers carry no bound parameters, but they print plain non-JSON lines that bypass the filter.)
- Given `status=2**70`, when it is logged, then the value is dropped. `status` accepts only an `int` from 100 to 599. `duration_ms` accepts only a number from 0 to a stated maximum.
- Given `error_type="jane.doe"`, when it is logged, then the value is dropped. `error_type` accepts only the shape of a class name, for example `([a-z_][a-z0-9_]*\.)*[A-Z][A-Za-z0-9_]*`.
- The README states the remaining limits: a slug-shaped name (for example `tenant_id="jane-doe"`) passes until the code checks against the list of known tenant keys; the client request ID is fixed by AIAD-243.
- The README states that the middleware sends the plain 500 itself. If someone adds `@app.exception_handler(Exception)`, the 500 must move into that handler, or the handler's response is dropped.
- Tests: every new test carries `@pytest.mark.req("REQ-070")` or `REQ-077`. Coverage >= 80% on changed lines.

## Dependencies
- AIAD-121

## Log
- 2026-11-17 (orchestrator): created
- 2026-11-18 (planner): PR #53 review, finding 4: the StaticPool case is now echo_pool="debug" with poolclass=StaticPool (every stdout line is JSON from the filter). Pool loggers carry no bound parameters; they print plain non-JSON lines. The logging_name="probe" case stays.
- 2026-11-18 (orchestrator): backlog -> ready (dependencies done)
- 2026-11-18 (backend-engineer): ready -> in_progress
- 2026-11-18 (backend-engineer): in_progress -> in_review
- 2026-11-18 (backend-engineer): Out of scope, not done: check tenant_id against the list of known tenant keys. It needs the tenant table at start-up. A slug-shaped name such as jane-doe still passes; the README states this limit.
- 2026-11-18 (orchestrator): in_review -> done
