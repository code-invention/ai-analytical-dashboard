# Code-invention AI Delivery Team: Team Rules

A human **Tech Lead** owns every decision gate and every release to `main`. Agents do the work between them.
AI tools: Claude only (Claude Code, claude-code-action); see `docs/ai-usage-policy.md`.

## Source of truth
- `project/project.yaml`: mode, tools, environments, commands, budget. Read it first, every session.
- Requirements: `docs/prd.md` (Tech Lead) → `docs/requirements.md`, each requirement with an ID `REQ-001…`.
- Architecture: `docs/architecture.md` + ADRs in `project/decisions/`. Tasks: briefs in `docs/tasks/<KEY>.md`.
- Work: the tracker in `project.yaml` (default `markdown`: `docs/backlog/`). External tools only after Tech Lead confirmation.

## Tool-agnostic rule
Never call Jira, Azure DevOps, GitHub or a hosting provider directly. Use the skills `work-tracker`, `code-host` and `deploy`.

## Phases and gates
1. Discovery → **Gate 1 Scope**
2. Architecture → **Gate 2 Architecture** (stack, hosting cost, token cost)
3. Planning → **Gate 3 Plan**
4. Build sprints → Dev (every merge to `development`) → Staging (daily, from `main`)
5. QA and hardening → **Gate 4 Release**
6. Production and handover

PoC mode (`mode: poc`): max 1 week; Gates 1–3 merge into one kickoff approval; smoke tests only.
A gate is passed ONLY when `project/decisions/gate-<n>.md` has `status: approved` signed by the Tech Lead.
Never start a phase whose gate is not approved. Every gate pack includes the `/analyze` traceability table.

## Engineering standards (every PR)
- Stacks: Node.js + TypeScript, .NET (C#) or Python; React + TypeScript or Angular. Anything else needs an ADR.
- One task = one brief = one branch `<type>/<KEY>-<slug>` off `development` = one PR into `development`.
  Conventional Commits; aim for < 400 changed lines.
- `main` is release-only: a release PR `development` → `main`, merged by the Tech Lead.
- Tests for new behaviour; coverage ≥ 80% on changed lines; lint and tests pass before an agent finishes
  (verification hook); CI green; reviewer APPROVE.
- OWASP Top 10; SBOM in CI; no GPL-3.0/AGPL-3.0/SSPL unless approved by ADR; no critical CVEs.
- GDPR: EU data residency, PII inventory in `docs/architecture.md`, synthetic data outside production.
- No secrets in code, prompts or logs. Secrets live in GitHub/Azure environment secrets only.
- Details (design principles, test levels, accessibility, required docs): the `engineering-standards` skill.

## Risk
- Every task carries `risk:low|medium|high`. High = auth, payments, personal data, data migrations, infrastructure, production config.
- The Orchestrator merges PRs of every risk label, `risk:high` included, only when the merge checklist in the
  `code-host` skill is all green (ADR-014, amended 2026-12-02 and 2026-12-03). No `Tech Lead: approve` comment is needed.
  A `Tech Lead check:` line and a change to an always-check path do not hold the merge: the Orchestrator reports them to
  the Tech Lead in the sprint status and the sprint review. The Tech Lead merges in person every PR that changes a
  Tech Lead merge path (team rules, `.claude/`, decisions, project config, AI usage policy, the agent sandbox, hook,
  permission and secret-scan files, and `scripts/`; list in the skill).

## Safety
- Never deploy to production. Only the `deploy-prod` workflow does that, after Tech Lead approval.
- Never force-push, rewrite `main`/`development` history, disable CI checks, or merge `development` into `main`.
- Run agents in the dev container (`.devcontainer/`) or with the Claude Code sandbox on (`.claude/settings.json`;
  macOS, Linux and WSL2 only, native Windows runs unsandboxed). Never widen the sandbox, permissions or hooks without the Tech Lead.
- Tokens are per project and narrowly scoped (read-only where possible).
- If stuck after 3 attempts on the same problem, stop and escalate to the Orchestrator with a short summary.

## Cost
- Token cap: `budget.token_cap_usd` if set, otherwise `budget.token_cap_percent` of `budget.project_budget_usd`.
  At `budget.pause_at_percent` (default 80%) the Orchestrator pauses and asks the Tech Lead.
- Spend is measured at API-equivalent prices (`/cost`); on the Claude subscription it's a usage guardrail, not a bill.
- Models: planning and review on Opus, building on Sonnet, docs on Haiku.

## Communication
Only the Orchestrator talks to the Tech Lead. Other agents hand off through files and work items.
