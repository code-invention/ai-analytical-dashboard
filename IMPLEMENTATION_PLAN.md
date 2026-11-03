# Implementation Plan: AI Delivery Team in Claude Code (VS Code)

Owner: Mendim Mustafa · Version 2 · 2026-10-06
Source plan: "AI Development Team — Implementation Plan" (Claude Docs)

This repo is the **starter template**. Work through the steps in order and tick the boxes as you go. Code-invention uses only Claude for AI-driven development: Claude Code with Claude models, and claude-code-action in CI.

The template stays under the personal account `mendimci` while it is being tested. It moves to the `code-invention` org after the pilot (step 22).

---

## Steps

### 1. Prerequisites
- [x] VS Code with the **Claude Code** extension (publisher: Anthropic) installed and signed in
- [x] Git, GitHub CLI (`gh auth login`), Node.js 20+, Docker
- [x] Windows only: Git Bash or WSL2, because the hooks in `.claude/hooks/` are bash scripts. WSL2 or the dev container is also needed for the sandbox (step 11)
- [x] A GitHub account or org where you can create a template repository (`mendimci` during testing)
- [x] A Claude subscription token for GitHub Actions: `claude setup-token`, stored as the repo secret `CLAUDE_CODE_OAUTH_TOKEN`, never in files. PR reviews then use the subscription and add no API cost. They share its usage limits with interactive sessions
- [ ] Later, only for external integrations: access to Jira, Azure DevOps or Notion with permission to authorize MCP access (step 22)

### 2. Publish the template repo
```bash
git init && git add .gitignore README.md && git commit -m "chore: initial commit"
gh repo create mendimci/ai-agents-development-team-template --private --source . --push
git checkout -b development && git push -u origin development
# Template files: feature branch -> PR into development; then release PR development -> main (Tech Lead merges)
gh repo edit mendimci/ai-agents-development-team-template --template
```
New repos copy only the default branch (`main`), so mark the repo as a template only after the first release PR is merged.
- [x] `/agents` lists the 10 agents, and `/` lists the commands. `mendimci/ai-agents-development-team-template` is a private template with `main` as default (2026-10-05)

### 3. Tailor team rules to Code-invention standards
- [x] Tech Lead interview on stacks, style, branching, coverage, security, accessibility and docs; result in `CLAUDE.md` and the `engineering-standards` skill (2026-10-05)

### 4. Lock the project.yaml schema
- [x] `project/project.schema.json` + `scripts/validate-project.mjs`, run in CI (2026-10-05)

### 5. CI/CD workflows
- [x] `ci.yml` (validate-project with script tests, build-test placeholder, sbom), `deploy-dev.yml`, `promote-staging.yml`, `deploy-prod.yml` (Gate 4 check and production environment), `claude.yml` (PR review on the subscription token) (2026-10-05)

### 6. PRD and backlog in the repo (no external tools to start)
- [x] PRD in `docs/prd.md`; markdown tracker with tickets in `docs/backlog/items/`, generated board `docs/backlog.md` and CLI `scripts/backlog.mjs`; `.mcp.json` starts empty (2026-10-06)

### 7. Verification gate
- [x] `SubagentStop` hook `.claude/hooks/verify.sh` runs `commands.lint` and `commands.test` from `project.yaml`; engineers can't finish until both pass, and they paste the evidence into the PR (2026-10-06)

### 8. Requirement traceability and /analyze
- [x] `REQ-xxx` IDs from the product-analyst through architecture, task briefs and tests; `scripts/trace.mjs` and `/analyze` write the gap table into every gate pack (2026-10-06)

### 9. Self-contained task briefs
- [x] The planner writes `docs/tasks/<KEY>.md` from `templates/task-brief.md`; engineers start from the brief in a fresh context (2026-10-06)

### 10. Risk labels and human review
- [x] `risk:low|medium|high` on every task; `/sprint` never merges a `risk:high` PR without the Tech Lead's approval on GitHub (2026-10-06)

### 11. Sprint review, sandbox and environment
- [x] `/sprint-review` writes `docs/sprint-reviews/sprint-<n>.md` (2026-10-06)
- [x] `/fix-review <PR>`: the engineer fixes the code review findings on the PR branch, replies to and resolves each comment, and repeats until APPROVE (2026-10-07)
- [x] Sandbox on in `.claude/settings.json`; Safety rules in `CLAUDE.md` (2026-10-06)
- [x] `.devcontainer/`, `scripts/setup.sh`, and a `SessionStart` environment check (2026-10-06)

### 12. Metrics, AI policy and a lean CLAUDE.md
- [x] DORA metrics, PR size, interventions and token cost in `docs/metrics.md`, reported by `/status` (2026-10-06)
- [x] `docs/ai-usage-policy.md`: Claude only, client data, secrets, contract clause, human accountability (2026-10-06)
- [x] `CLAUDE.md` under 60 lines, situational guidance in skills; the reviewer flags only correctness, security, requirement gaps and risk (2026-10-06)

### 13. Sandbox project: dry run with a sample PRD
The sandbox is a separate repo, run exactly like a real project in its own VS Code window. This template repo is not touched during the dry run.
- [ ] `gh repo create mendimci/sandbox-leave-app --template mendimci/ai-agents-development-team-template --private --clone`, then create and push `development`
- [ ] Open it in the dev container (or WSL2), so the sandbox is active
- [ ] Write a small sample PRD in `docs/prd.md` from `templates/prd-template.md` (e.g. "Internal leave-request app") and commit it
- [ ] Run `/setup-project` (mode: `full`, tracker `markdown`); its connection check must pass, and it creates the `risk:*` labels
- [ ] Markdown adapter contract test: using the work-tracker skill, create an epic, a story and a task, move the task through every state, link a PR URL, query by state, comment, check the board, delete the test items. Write the results to `docs/adapter-tests/markdown.md`
- [ ] Run `/kickoff`

### 14. Review and tune Gates 1–3
- [ ] Read `docs/open-questions.md`, `docs/requirements.md` (REQ IDs) and `project/decisions/gate-1.md` (traceability section)
- [ ] `/gate 1 approve` (or `reject` with notes), then let the architect and planner run. Review `docs/architecture.md` (requirement mapping), the ADRs, `docs/plan.md`, the task briefs in `docs/tasks/` and the board
- [ ] Log every correction in `docs/metrics.md` (what, which agent, why)
- [ ] Apply the fixes in the template repo (one PR per fix, then a release PR to `main`), and pull them into the sandbox (README, "Maintaining this template")

Prompt to improve the agents from your notes:
> Read docs/metrics.md. For each correction, propose a specific change to the agent file in .claude/agents/ or a skill that would have prevented it. Show the diffs and wait for my approval.

Exit check: Gates 1–3 are reachable with only light edits from the Tech Lead, and `/analyze` shows no gaps at Gate 3.

### 15. GitHub setup (in the sandbox repo)
- [ ] Branch protection on `development` and `main`: PR required, status checks `ci / build-test`, `ci / sbom` and `ci / validate-project` required, no force-push
- [ ] Environments: `dev`, `staging`, `production` (production: **Tech Lead as required reviewer**)
- [ ] Secrets: `CLAUDE_CODE_OAUTH_TOKEN`, `PORTAINER_DEV_WEBHOOK`, `PORTAINER_STAGING_WEBHOOK`. Every token per project and narrowly scoped
- [ ] Claude GitHub App installed (github.com/apps/claude), so `claude.yml` can review PRs

### 16. Portainer
- [ ] A dev stack and a staging stack in Portainer that pull `ghcr.io/<owner>/<repo>:dev` and `:staging`
- [ ] A stack webhook for each, saved as the secrets above

### 17. First sprints
- [ ] After Gate 2, the devops-engineer fills `commands:` in `project.yaml` and replaces the `build-test` placeholder:
  > Use the devops-engineer subagent: set commands (install, lint, test, build) in project.yaml for the chosen stack, replace the build-test placeholder in .github/workflows/ci.yml, add a Dockerfile and a Portainer stack file, and add a /health endpoint check after deploy-dev.
- [ ] `/sprint 1`: one task end to end. Brief → branch → verification hook → PR with evidence → CI and SBOM → review → merge → Dev deploy
- [ ] `/sprint 2`: two engineers in parallel (worktrees), including one `risk:high` task that waits for your approval
- [ ] `/sprint-review 1`, and read the PRs it picks
- [ ] Trigger `promote-staging` once: `gh workflow run promote-staging.yml`
- [ ] Test the safety hooks: ask Claude to `git push --force` and to run `deploy-prod` (both blocked), and make a test fail before an engineer finishes (it must keep working)

Exit check: a work item goes from *Ready* to merged and live on Dev with no human writing code; the SBOM is generated on every PR.

### 18. Pilot (rebuild an existing internal project)
- [ ] Pick the internal project to rebuild (only once step 17 passes)
- [ ] Create the repo from the template; write or reuse its PRD in `docs/prd.md`; run `/setup-project` and `/kickoff`
- [ ] Track in `docs/metrics.md` for every phase: DORA metrics, PR size, Tech Lead interventions (and why), token cost per phase and agent, defects found in QA
- [ ] `/qa staging`, `/release`, then approve Gate 4 and the production deploy in GitHub
- [ ] Compare with the original project: time, cost, code quality, test coverage, SBOM findings

Exit check: the pilot is delivered, and the Tech Lead has reviewed the comparison and the intervention log.

### 19. Harden
- [ ] Fix the top 5 intervention causes (agent prompts, skills, gates)
- [ ] Set real per-project token budgets from the pilot data (replace the provisional cap)
- [ ] Write `docs/operator-runbook.md`: how a Tech Lead runs a project with this team

### 20. Template updates for existing projects
- [ ] Decide how projects receive template updates (sync PR workflow with `.templatesyncignore`, or a Claude Code plugin plus reusable workflows); tag template releases and keep a CHANGELOG

### 21. Integrations (each only after Tech Lead confirmation)
Use `/setup-project tracker` or `docs` with `.mcp.integrations.example.json`.
- [ ] Jira: company-managed project template (Backlog → Selected for Development → In Progress → In Review → Done) and the contract test against it
- [ ] Notion: "PRDs" and "Decision log" databases, PRD page template from `templates/prd-template.md`
- [ ] Azure DevOps adapter test, and an Azure Pipelines variant of the workflows
- [ ] A migration from `docs/backlog/` to the external tracker for projects that switch mid-way

### 22. Scale
- [ ] Transfer the template repo from `mendimci` to the `code-invention` org and update the `mendimci/...` references in README.md and this plan
- [ ] Revisit separate frontend/backend repos once tickets and docs live in external tools
- [ ] First client project, with a human engineer shadowing

---

## Running a project (cheat sheet)

| Step | Who | Action |
| --- | --- | --- |
| 1 | Tech Lead | `gh repo create <owner>/<name> --template mendimci/ai-agents-development-team-template --private --clone`, push `development`, open in the dev container |
| 2 | Tech Lead | PRD in `docs/prd.md` (from `templates/prd-template.md`) |
| 3 | Tech Lead | `/setup-project` (tools, environments, commands, budget, secrets checklist, risk labels) |
| 4 | Agents | `/kickoff`: Discovery (PoC: + Architecture + Planning) |
| 5 | Tech Lead | `/gate 1 approve` … `/gate 3 approve` (PoC: `/gate kickoff approve`); each pack includes `/analyze` |
| 6 | Agents | `/sprint` repeatedly, then `/sprint-review <n>`; Dev updates on every merge, Staging daily |
| 7 | Tech Lead | Approve `risk:high` PRs on GitHub; read the PRs the sprint review picks |
| 8 | Agents | `/qa staging`, `/release` |
| 9 | Tech Lead | `/gate 4 approve`, then approve the `deploy-prod` run in GitHub |
| any | Tech Lead | `/status` (phase, gates, work, DORA metrics, spend) |

## What's in this template

| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Team rules (under 60 lines): gates, standards, risk, safety, cost |
| `.claude/agents/` | 10 subagents: orchestrator, product-analyst, solution-architect, planner, backend-engineer, frontend-engineer, code-reviewer, qa-engineer, devops-engineer, tech-writer |
| `.claude/commands/` | `/setup-project`, `/kickoff`, `/gate`, `/analyze`, `/sprint`, `/fix-review`, `/sprint-review`, `/qa`, `/release`, `/status` |
| `.claude/skills/` | Neutral interfaces (`work-tracker` + markdown (default)/Jira/Azure DevOps/GitHub adapters, `code-host`, `deploy`) and know-how (`engineering-standards`, `write-story`, `write-adr`, `estimate-task`, `gate-pack`, `sbom`) |
| `.claude/hooks/` + `settings.json` | Guard hooks (force-push, prod deploys, destructive commands, secrets), the verification gate (`verify.sh`), the environment check (`session-check.sh`), sandbox and permission rules |
| `.devcontainer/` | Ready-made environment: Node LTS, git, gh, Docker-in-Docker, Claude Code |
| `.mcp.json`, `.mcp.integrations.example.json` | Empty by default; Atlassian, Notion, GitHub and Azure DevOps servers to copy in when an integration is enabled |
| `project/project.example.yaml`, `project.schema.json` | Per-project config filled by `/setup-project` (incl. `commands:`), and its schema |
| `.template-only` | Template-maintenance files (this plan, the template README) that `/setup-project` removes in new projects |
| `scripts/` | `setup.sh`, backlog CLI, traceability (`trace.mjs`), validators, licence check, config reader, health check, with tests |
| `templates/` | PRD, task brief, gate pack, sprint review, ADR |
| `docs/` | `prd.md`, backlog and board, task briefs, traceability, sprint reviews, `metrics.md`, `ai-usage-policy.md` and the project docs agents write |
| `.github/workflows/` | CI + SBOM, Claude PR review, Dev deploy, daily Staging promotion, gated Production |

## Notes and limits

- The sandbox runs on macOS, Linux and WSL2. On native Windows, Claude Code runs commands unsandboxed and only prints a "Sandbox disabled" notice, so use the dev container or WSL2 there.
- The verification hook does nothing until `commands.lint` and `commands.test` are set in `project.yaml` (after Gate 2).
- MCP endpoints change over time. If one fails, check the vendor's docs: Atlassian `https://mcp.atlassian.com/v1/mcp`, Notion `https://mcp.notion.com/mcp`, GitHub `https://api.githubcopilot.com/mcp/`, Azure DevOps `npx -y @azure-devops/mcp@2.10.0 <org>`.
- Agents without a `tools:` line inherit all tools. Those that only need files (architect, reviewer, tech writer) are restricted.
- `deploy-prod` cannot be triggered by agents (hook + permission deny + GitHub environment reviewers).
- The CI `build-test` job is a placeholder until the stack is chosen at Gate 2.

## Practices we follow

Sources are the public practice each item is based on; the README has the same list with links. Everything is implemented with Claude Code features only. No other vendor's tools or config files are used.

| Practice | Source | Where it lives in this template |
| --- | --- | --- |
| Project memory: a short, always-loaded rules file | Anthropic Claude Code docs (CLAUDE.md, best practices) | `CLAUDE.md` |
| Keep the rules file lean; load situational guidance on demand | Anthropic Claude Code docs (memory, Agent Skills) | `CLAUDE.md` under 60 lines; `.claude/skills/engineering-standards/` preloaded by agents |
| Spec-driven phases with human approval between them (requirements → design → tasks → build) | GitHub Spec Kit; AWS Kiro; BMAD | Phases and gates in `CLAUDE.md`; `/kickoff`, `/gate`; `project/decisions/gate-*.md` |
| Specialist agents with their own role, tools and model | BMAD agent roles; Anthropic subagents | `.claude/agents/` (Opus plans and reviews, Sonnet builds, Haiku documents) |
| Fresh-context review by a separate agent | Anthropic Claude Code best practices | `code-reviewer` agent; `claude.yml` review on every PR |
| Guardrail hooks for destructive actions and secrets | Anthropic Claude Code docs (hooks) | `.claude/hooks/guard-bash.sh`, `guard-secrets.sh`; permission deny rules |
| Small batches: one task, one branch, one PR | DORA (working in small batches) | `CLAUDE.md` standards; `estimate-task` skill; PR size in `docs/metrics.md` |
| Parallel agents in isolated git worktrees | Anthropic Claude Code docs (worktrees) | `/sprint`, `.worktrees/` |
| CLI tools before MCP servers | Anthropic Claude Code best practices | `gh` in `code-host`; `scripts/backlog.mjs`; `.mcp.json` empty by default |
| Skills for repeatable know-how | Anthropic Agent Skills | `.claude/skills/` |
| Log human interventions to improve the agents | DORA 2025 report (AI-assisted software development) | Interventions table in `docs/metrics.md`; step 14 prompt |
| Verification gate: agents prove their work with tests before finishing | Anthropic Claude Code best practices (give Claude a way to verify its work; show evidence) | `.claude/hooks/verify.sh` (`SubagentStop`); `commands:` in `project.yaml`; Evidence in the PR template |
| Requirement IDs traced to design, tasks and tests; consistency check | AWS Kiro specs (requirements → design → tasks); GitHub Spec Kit (checking the work against the spec) | `REQ-xxx` in agents; `scripts/trace.mjs`; `/analyze`; Traceability in every gate pack |
| Self-contained task briefs for a fresh context | Anthropic Claude Code best practices (self-contained specs); GitHub Spec Kit (tasks); GitHub Copilot coding agent | `templates/task-brief.md`; `docs/tasks/<KEY>.md`; planner, engineers, `/sprint` |
| Human review in proportion to risk | Thoughtworks Tech Radar, Nov 2025 (complacency with AI-generated code: Hold) | `risk:*` labels; `CLAUDE.md` Risk; reviewer and `/sprint` hold `risk:high` for the Tech Lead |
| Keep humans able to understand the code | Thoughtworks Tech Radar, Nov 2025 (complacency with AI-generated code) | `/sprint-review`, `templates/sprint-review.md`, `docs/sprint-reviews/` |
| Sandboxed execution and least-privilege tokens | Anthropic Claude Code docs (sandboxing, security) | `sandbox` in `.claude/settings.json`; Safety in `CLAUDE.md`; per-project scoped tokens |
| Ready-made, reproducible agent environment | Anthropic dev container reference; GitHub Copilot coding agent (setup steps); OpenAI Codex cloud (environment setup) | `.devcontainer/`, `scripts/setup.sh`, `.claude/hooks/session-check.sh` |
| Delivery metrics, including deployment rework rate | DORA software delivery metrics | `docs/metrics.md`; `/status` |
| A clear, communicated AI usage policy | DORA AI Capabilities Model | `docs/ai-usage-policy.md`; handover pack; `CLAUDE.md` |
| Review for correctness, security and requirements, not style | Anthropic best practices; Thoughtworks Tech Radar | `code-reviewer` agent |
