# AIAD-407: Show the provider error type and HTTP status when an evaluation case fails with ModelProviderError

**Story:** AIAD-53 · **Requirement IDs:** REQ-041, REQ-077 · **Labels:** backend · **Estimate:** S · **Sprint:** 2 (rank 320.5; Tech Lead 2026-12-08, main session)
**Risk:** risk:low — Log lines and an error attribute only; no data, auth or configuration change. The PR merges only when the merge checklist in the `code-host` skill is all green (ADR-014).
**Depends on:** none
**Branch:** `fix/AIAD-407-eval-provider-error-log` off `development` · **Approx. changed lines:** 100 (tests included) · **Tokens:** ≈0.5M
**Planned:** 2026-12-08 (planner), from bug AIAD-407 (`docs/backlog/items/AIAD-407.md`: steps, facts and cause).

## Goal
When an evaluation case or a judge call fails with `ModelProviderError`, the log line shows the SDK error type and the HTTP status, so that a reader can tell a spent quota from a rejected key or an outage. The line never shows message text.

## Context
- Why: on 2026-12-08 the Dev evaluation scored 0/10 twice, and each line said only `evaluation case <id> failed: ModelProviderError`. The cause (confirmed by IT Ops) was a provider quota error of the 429 type: the prepaid credit balance had reached zero. The log did not show it.
- `backend/src/aiad/ai_provider/base.py`: `ModelProviderError(message, status_code)` keeps `status_code` as an attribute. `_wrap(err: APIError)` (about lines 25-28) puts the SDK class name only into the message. Add an attribute `error_type: str | None` (default None) and set it in `_wrap` to `type(err).__name__`. Keep the constructor backward compatible.
- `backend/src/aiad/eval/runner.py` (`run_cases`, about line 126): `except Exception` logs `type(error).__name__`. For a `ModelProviderError`, log `evaluation case <id> failed: ModelProviderError <error_type> <status_code>` (use `-` for a missing value). Other exceptions: unchanged.
- `backend/src/aiad/eval/grading.py` (about line 128): the judge line gets the same two values.
- The "failed cases" summary line in `runner.py` (`lines()`) shows the type and status per failed case when they exist, for example `failed cases c1 (RateLimitError 429), c2`. Store the two values on `CaseResult` (optional fields).
- Read first: `CLAUDE.md`, `project/project.yaml`; the `engineering-standards` skill. Requirement text: `docs/requirements.md`, `### REQ-041`, `### REQ-077`.

## Constraints
- Never log the exception message, the question, the answer or a secret (REQ-077).
- No new dependency. One PR into `development`, Conventional Commits, under 400 changed lines. Do not change a Tech Lead merge path.

## Out of scope
- A retry or a quota alert. Any change to the provider configuration on Dev.

## Done when
- [ ] Given an agent that raises `ModelProviderError` with `error_type="RateLimitError"` and `status_code=429`, when `run_cases` runs, then the case line holds `RateLimitError` and `429` and no message text (REQ-041, REQ-077).
- [ ] Given an agent that raises a `ValueError("secret question text")`, then the line holds `ValueError` only (REQ-077).
- [ ] Given a judge call that fails with `ModelProviderError`, then the judge line holds the type and the status (REQ-041).
- [ ] Given `_wrap` of an SDK `RateLimitError` with status 429, then `error_type == "RateLimitError"` and `status_code == 429`.
- [ ] The "failed cases" summary shows the type and status of each failed case that has them.
- [ ] Tests carry their requirement ID; coverage >= 80% on changed lines.
- [ ] End-to-end check: `cd backend && uv run pytest -q tests/eval tests/ai_provider`
- [ ] Lint, type check and tests green; CI green; reviewer APPROVE; the `code-host` merge checklist all green (ADR-014).
- [ ] Item AIAD-407 moved through `in_progress` → `in_review` (with PR link) → `done` with `node scripts/backlog.mjs`.
