# Code-invention AI Delivery Team: Claude Code template

A team of 10 Claude Code agents that takes a PRD to a released product.
Agents write the requirements, architecture, plan, code, tests and docs. A human **Tech Lead** supervises: they approve four gates, review the work at each gate, and are the only one who can release to production.

Rolling the template out at Code-invention? Follow **[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)**.

## How a project runs

```mermaid
flowchart LR
  PRD[docs/prd.md] --> D[Discovery]
  D --> G1{{Gate 1<br/>Scope}}
  G1 --> A[Architecture]
  A --> G2{{Gate 2<br/>Architecture}}
  G2 --> P[Planning]
  P --> G3{{Gate 3<br/>Plan}}
  G3 --> S[Build sprints<br/>Dev + Staging]
  S --> Q[QA and release prep]
  Q --> G4{{Gate 4<br/>Release}}
  G4 --> PR[Production<br/>Tech Lead approves the deploy]
```

- At the end of each phase, the Orchestrator writes a one-page **gate pack** to `project/decisions/gate-<n>.md` and stops.
- Work continues only after the Tech Lead runs `/gate <n> approve`. `/gate <n> reject <notes>` sends the notes back to the agent that did the work.
- **PoC mode** (`mode: poc`, at most one week) merges Gates 1–3 into one kickoff approval (`/gate kickoff approve`) and runs smoke tests only.

## Who does what

| Tech Lead (human) | Agents |
| --- | --- |
| Writes the PRD in `docs/prd.md` | Turn the PRD into stories, architecture, a plan and tickets in `docs/backlog/` |
| Runs `/setup-project` and answers its questions | Implement tasks, open PRs, review each other's PRs, fix findings |
| Answers open questions; approves or rejects each gate | Trace every requirement (`REQ-xxx`) to design, tasks and tests |
| Approves every `risk:high` PR on GitHub | Write a self-contained brief per task, then build it in a fresh context |
| Reads the sprint review and the PRs it picks | Prove each task with lint and test output before finishing |
| Merges release PRs from `development` into `main` | Run CI, deploy to Dev on every merge and to Staging daily |
| Approves the production deploy in GitHub | Test, file bugs, write docs; track metrics and pause at 80% of the budget |

Only the Orchestrator talks to the Tech Lead. The other agents hand work to each other through files and work items.

## Start a new project

1. Create the repo from the template, and the `development` branch (new repos copy only `main`):
   ```bash
   gh repo create <owner>/<name> --template mendimci/ai-agents-development-team-template --private --clone
   cd <name> && git checkout -b development && git push -u origin development
   ```
2. Install the Claude GitHub App on the repo, then run `claude setup-token` and `gh secret set CLAUDE_CODE_OAUTH_TOKEN` (paste the token at the prompt). Before the first deploy, also set `PORTAINER_DEV_WEBHOOK` and `PORTAINER_STAGING_WEBHOOK`.
3. Copy [templates/prd-template.md](templates/prd-template.md) to `docs/prd.md`, fill it in, and commit it.
4. Open the folder in VS Code, preferably with **Reopen in Container** (`.devcontainer/`: Node LTS, git, gh, Docker, Claude Code, and `scripts/setup.sh` runs automatically). In the Claude panel, run `/setup-project`. It removes the template-only files and writes a project README in place of this one, asks about tools, environments and budget, checks every connection, and commits `project/project.yaml`.
5. Run `/kickoff`, then follow the gates.

Nothing external is needed to start: the PRD, tickets, board and decisions are all files in the repo.

## Commands

| Command | Run by | When | What happens |
| --- | --- | --- | --- |
| `/setup-project [area]` | Tech Lead | Once at the start; again to change one area (e.g. `tracker`) | Interviews you, writes and validates `project/project.yaml`, prints a pass/fail connection table |
| `/kickoff` | Tech Lead | After setup | Reads `docs/prd.md`, runs Discovery, prepares Gate 1 (PoC: also Architecture and Planning, then one kickoff gate) |
| `/gate <n> approve\|reject [notes]` | Tech Lead only | After reading a gate pack | Records the decision, marks that gate's ADRs accepted, starts the next phase or routes the notes back |
| `/analyze [phase]` | Anyone | Before every gate (run automatically by the gate pack) | Checks that every `REQ-xxx` has a design element, a task and a test; writes the gap table to `docs/traceability.md` |
| `/sprint [n]` | Tech Lead | After Gate 3, repeatedly | Picks up to `n` ready tasks (default 2), hands each engineer only its brief, builds in parallel worktrees, reviews, merges into `development`; holds `risk:high` PRs for your approval |
| `/fix-review <PR>` | Tech Lead | After the code review on GitHub posts findings on a PR | Reads the reviewer's comments, sorts them (fix / no change / out of scope / ask you), has the engineer fix them on the PR branch, replies under each comment and resolves it, then repeats until the review says APPROVE (at most 3 rounds). Never merges |
| `/sprint-review <n>` | Tech Lead | End of each sprint | Writes `docs/sprint-reviews/sprint-<n>.md`: what changed and why, architecture diagram, new ADRs, requirement coverage, and the PRs you should read |
| `/qa [dev\|staging]` | Tech Lead | Once features reach Dev, and before release | Runs against Staging unless `dev` is given: integration and E2E tests, files bugs, updates `docs/qa-report.md` |
| `/release` | Tech Lead | When QA passes | Final QA, SBOM report, runbook and docs, then the Gate 4 pack |
| `/status` | Anyone | Any time | Phase, gates, work items by state, last deploys, DORA metrics (lead time, deploy frequency, change failure and rework rate), PR size, token usage, decisions waiting |

## Agents

| Agent | Model | Phase | Produces |
| --- | --- | --- | --- |
| orchestrator | Opus | All | Decides who works next, writes gate packs, tracks budget, talks to the Tech Lead |
| product-analyst | Opus | Discovery | `docs/open-questions.md`, `docs/requirements.md` with `REQ-xxx` IDs, epics and stories in the tracker |
| solution-architect | Opus | Architecture | `docs/architecture.md` with a requirement mapping, ADRs, `docs/api/openapi.yaml`, hosting and token cost estimate |
| planner | Opus | Planning | Tasks sized to one PR, each with a `risk:*` label and a brief in `docs/tasks/<KEY>.md`; `docs/plan.md` |
| backend-engineer | Sonnet | Build | APIs, services, data layer, tests, PR with test evidence |
| frontend-engineer | Sonnet | Build | Accessible UI (WCAG 2.1 AA), component tests, PR with test evidence |
| devops-engineer | Sonnet | Build | `commands:` in `project.yaml`, CI/CD, Dockerfile, infrastructure as code, deploys, `docs/runbook.md` |
| code-reviewer | Opus | Every PR | APPROVE or REQUEST_CHANGES with correctness, security and requirement findings and the risk level; `docs/sbom-report.md` at release |
| qa-engineer | Sonnet | QA | `docs/test-plan.md` and tests tagged with `REQ-xxx`, bugs, `docs/qa-report.md` |
| tech-writer | Haiku | End of each sprint, release | README, API docs, user guide, `docs/handover.md` (including the AI usage policy) |

The engineers, QA, DevOps and the reviewer preload the `engineering-standards` skill (style, design principles, test levels, accessibility, required docs), which keeps `CLAUDE.md` short.

Agents never call Jira, Azure DevOps or GitHub directly. They use the neutral skills `work-tracker`, `code-host` and `deploy`, which read `project.yaml` and pick the right adapter. Changing a project's tracker is a config change, not a prompt change.

## Backlog and board

By default (`tools.tracker.provider: markdown`) tickets live in the repo:

- `docs/backlog/items/<KEY>.md`: one file per epic, story, task or bug. Its front matter holds the type, title, status, parent, labels, estimate and PR link, and the body holds the description, acceptance criteria and a dated log.
- `docs/backlog.md`: the board. It lists epics with their progress, then tickets grouped by status (in progress, in review, ready, backlog, done). It's generated, so never edit it by hand.

Agents change tickets with `node scripts/backlog.mjs` (`new`, `move`, `set`, `comment`, `list`, `delete`, `rekey`, `render`), inside the same PR as the work. You can do the same, or edit a ticket file and run `node scripts/backlog.mjs render`. CI fails when the board doesn't match the ticket files.

**Later: Jira, Azure DevOps or Notion.** The adapters are ready, but each project enables them only after the Tech Lead confirms. Run `/setup-project tracker` (or `docs`): it copies the MCP server from `.mcp.integrations.example.json`, connects it, and maps the states.

## Branches and environments

| Branch | Gets code from | Deploys to |
| --- | --- | --- |
| `<type>/<ticket>-<slug>` | One task, one PR | — |
| `development` | Task PRs, after CI and agent review | **Dev**, on every merge |
| `main` | Release PRs, merged by the Tech Lead | **Staging**, each weekday at 05:00 UTC or on demand; **Production**, manually |

Production runs only through the `deploy-prod` workflow. It checks that Gate 4 is approved and waits for the Tech Lead's approval in the GitHub `production` environment.

## Quality and safety guardrails

- **Every PR:** CI must be green: `validate-project`, `build-test`, and `sbom` (no critical CVEs, no GPL-3.0, AGPL-3.0 or SSPL licences). The code-reviewer agent must approve. It runs during `/sprint`, and again on GitHub for every non-draft PR through `claude.yml`.
- **Verification gate:** when a backend, frontend or DevOps engineer tries to finish, a `SubagentStop` hook runs the project's `commands.lint` and `commands.test`. While they fail, the agent has to keep working. The passing output goes into the PR as evidence.
- **Risk:** every task has a `risk:low|medium|high` label. `risk:high` (auth, payments, personal data, data migrations, infrastructure, production config) merges only after the Tech Lead approves the PR on GitHub.
- **Traceability:** `/analyze` shows which requirements still lack a design, a task or a test, and every gate pack includes it.
- **Standards** in [CLAUDE.md](CLAUDE.md) and the `engineering-standards` skill:
  - preferred stacks, standard linters, sparse comments, design principles
  - 80% coverage on changed lines; unit, integration, E2E and contract tests
  - OWASP Top 10, GDPR, WCAG 2.1 AA, and the docs every project must have
- **Hooks and permissions** in `.claude/`:
  - a shell hook blocks force-pushes, production deploys and destructive commands
  - a write hook refuses file content that looks like a secret (cloud keys, tokens, private keys)
  - permission rules stop agents reading `.env` files and `secrets/` folders
  - a session hook warns at startup when git, gh login, Node, the script dependencies or `project.yaml` are missing
- **Escalation:** an agent that is stuck after 3 attempts stops and escalates to the Tech Lead through the Orchestrator.
- **AI usage policy:** [docs/ai-usage-policy.md](docs/ai-usage-policy.md) covers Claude-only tools and models, client data, secrets, a contract clause and human accountability. It ships with every project and goes into the handover pack.

## Running agents safely

- **Use the dev container or the sandbox.** `.claude/settings.json` turns on Claude Code's sandbox, which limits shell commands to the project folder and to allowed hosts (GitHub, npm, PyPI, NuGet). It works on macOS, Linux and WSL2. **On native Windows, commands run unsandboxed** (Claude Code prints "Sandbox disabled… Commands will run WITHOUT sandboxing" at startup), so on Windows open the project in the dev container or in WSL2.
- **Give each project its own narrow tokens.** Use per-project, fine-grained tokens with the smallest scope that works (read-only where possible), stored only in GitHub/Azure environment secrets.
- **Don't loosen the guardrails casually.** Widening the sandbox, permissions or hooks is a Tech Lead decision.

## Best practices we follow

Each practice below is already built into this template, with a plain explanation and the public source it comes from. We use only Claude (Claude Code and claude-code-action); the other vendors are cited only as sources of the idea.

| Practice | In plain words | Where it lives | Source |
| --- | --- | --- | --- |
| Short rules file | One short file of team rules that Claude reads every session. A line stays only if removing it would make Claude make mistakes. | `CLAUDE.md` (under 60 lines) | [Claude Code best practices: write an effective CLAUDE.md](https://code.claude.com/docs/en/best-practices) |
| Skills for detailed guidance | Detailed how-to guidance is loaded only when it's needed, so the rules file stays short. | `.claude/skills/` (e.g. `engineering-standards`) | [Claude Code: skills](https://code.claude.com/docs/en/skills) |
| Interview first | Claude asks the Tech Lead questions before setting up or writing requirements, instead of guessing. | `/setup-project`, product-analyst open questions | [Claude Code best practices: let Claude interview you](https://code.claude.com/docs/en/best-practices) |
| Plan before code, approved step by step | Requirements, then design, then tasks, then code. A human approves each step before the next one starts. | Phases and gates in `CLAUDE.md`; `/gate` | [GitHub Spec Kit](https://github.com/github/spec-kit); [Kiro specs](https://kiro.dev/docs/specs/); [Claude Code best practices: explore, plan, code](https://code.claude.com/docs/en/best-practices) |
| Specialist agents | Each role (analyst, architect, engineer, reviewer, QA…) is its own agent with its own instructions, tools and model. | `.claude/agents/` | [Claude Code: subagents](https://code.claude.com/docs/en/sub-agents); [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD) |
| Cheapest capable model | Big thinking on Opus, building on Sonnet, writing docs on Haiku. | `model:` in each agent file | [Claude Code: subagents](https://code.claude.com/docs/en/sub-agents) |
| Self-contained task briefs | Each task is written so an agent starting from scratch can do it: the files, the limits, what's out of scope, and one command that proves it works. | `templates/task-brief.md`, `docs/tasks/` | [Claude Code best practices: self-contained specs](https://code.claude.com/docs/en/best-practices); [GitHub Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |
| Prove it before "done" | An engineer agent can't finish until lint and tests pass, and it pastes the output into the PR as proof. | `.claude/hooks/verify.sh`, PR "Evidence" section | [Claude Code best practices: give Claude a way to verify its work](https://code.claude.com/docs/en/best-practices); [Claude Code: hooks](https://code.claude.com/docs/en/hooks) |
| Fresh-eyes review | A separate agent reviews every change without seeing how it was written, so it isn't biased toward it. | `code-reviewer` agent; `claude.yml` on every PR; `/fix-review` sends the findings back to the engineer | [Claude Code best practices: writer/reviewer and adversarial review](https://code.claude.com/docs/en/best-practices); [Claude Code GitHub Actions](https://code.claude.com/docs/en/github-actions) |
| Review what matters | The reviewer reports only bugs, security problems and missed requirements, not style, so we don't over-engineer. | `code-reviewer` agent | [Claude Code best practices: add an adversarial review step](https://code.claude.com/docs/en/best-practices) |
| Requirement traceability | Every requirement gets an ID that we follow to its design, task and test, so nothing gets lost. | `REQ-xxx`; `scripts/trace.mjs`; `/analyze` in every gate pack | [Kiro specs](https://kiro.dev/docs/specs/) (requirements → design → tasks); [GitHub Spec Kit](https://github.com/github/spec-kit) (checking the work against the spec) |
| Small batches | One task, one branch, one small PR: easier to review, safer to ship. | `CLAUDE.md`; `estimate-task` skill; PR size in `docs/metrics.md` | [DORA: working in small batches](https://dora.dev/capabilities/working-in-small-batches/) |
| Parallel work without collisions | Two agents can work at the same time, each in its own copy of the repo. | `/sprint`, `.worktrees/` | [Claude Code: worktrees](https://code.claude.com/docs/en/worktrees) |
| Command-line tools first | Agents use command-line tools (`gh`, our backlog script) first; external connectors only when needed. | `code-host` skill; `scripts/backlog.mjs`; empty `.mcp.json` | [Claude Code best practices: use CLI tools](https://code.claude.com/docs/en/best-practices) |
| Guard hooks | Scripts block dangerous commands (force-push, production deploy) and secrets, every time, without relying on the agent to remember. | `.claude/hooks/guard-bash.sh`, `guard-secrets.sh` | [Claude Code: hooks guide](https://code.claude.com/docs/en/hooks-guide) |
| Human review by risk | Changes to login, payments, personal data, databases, infrastructure or production config wait for the Tech Lead's approval. | `risk:*` labels; `/sprint`; `code-reviewer` | [Thoughtworks Tech Radar: complacency with AI-generated code](https://www.thoughtworks.com/radar/techniques/complacency-with-ai-generated-code) |
| Humans keep understanding the code | After each sprint, a short review shows what changed and why, and picks a few PRs for the Tech Lead to read. | `/sprint-review`, `docs/sprint-reviews/` | [Thoughtworks Tech Radar: complacency with AI-generated code](https://www.thoughtworks.com/radar/techniques/complacency-with-ai-generated-code) |
| Sandbox and least privilege | Agent commands can reach only the project folder and approved websites; tokens are per project with the fewest rights that work. | `sandbox` in `.claude/settings.json`; Safety in `CLAUDE.md` | [Claude Code: sandboxing](https://code.claude.com/docs/en/sandboxing); [Claude Code: security](https://code.claude.com/docs/en/security) |
| Ready-made environment | One container gives every agent and person the same tools, already installed. | `.devcontainer/`, `scripts/setup.sh`, session check | [Claude Code: dev containers](https://code.claude.com/docs/en/devcontainer); [GitHub Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) (setup steps); [Codex cloud](https://learn.chatgpt.com/docs/cloud) |
| Delivery metrics | We measure how fast and how safely we ship, the industry-standard way: lead time, deploy frequency, change failures, rework. | `docs/metrics.md`; `/status` | [DORA software delivery metrics](https://dora.dev/guides/dora-metrics/) |
| Learn from corrections | Every time the Tech Lead has to correct an agent, we write it down and improve that agent. | Interventions in `docs/metrics.md` | [DORA 2025 report (AI-assisted software development)](https://dora.dev/research/2025/dora-report/) |
| Written AI policy | A short policy says which AI we use, what data it may see, and who is accountable. | `docs/ai-usage-policy.md` | [DORA AI Capabilities Model](https://dora.dev/ai/capabilities-model/report/) |

## Cost

Agents in VS Code and the Claude PR review in GitHub Actions both run on your Claude subscription (`CLAUDE_CODE_OAUTH_TOKEN`), so there is no separate API bill. The budget in `project.yaml` works as a usage guardrail: `token_cap_percent` of the project budget, or `token_cap_usd` when set (it wins). The Orchestrator pauses at `pause_at_percent` of the cap (default 80%) and asks the Tech Lead. Use `/cost` to see a session's usage at API prices.

## What's in the repo

| Path | Purpose |
| --- | --- |
| `CLAUDE.md` | Team rules (under 60 lines): gates, standards, risk, safety, cost |
| `.claude/agents/`, `.claude/commands/`, `.claude/skills/` | The agents, slash commands, and neutral and know-how skills (incl. `engineering-standards`) |
| `.claude/hooks/`, `.claude/settings.json` | Guard hooks, verification gate (`verify.sh`), environment check (`session-check.sh`), sandbox and permission rules |
| `.devcontainer/` | Ready-made environment for running agents (Node LTS, git, gh, Docker-in-Docker, Claude Code) |
| `.mcp.json`, `.mcp.integrations.example.json` | No MCP servers by default; Jira, Notion, GitHub and Azure DevOps servers ready to copy in when an integration is enabled |
| `project/` | `project.yaml` (per project, incl. `commands:`), its schema and example, and `decisions/` for gate packs and ADRs |
| `templates/` | PRD, task brief, gate pack, sprint review and ADR templates |
| `.github/workflows/` | `ci`, `deploy-dev`, `promote-staging`, `deploy-prod`, `claude` (PR review) |
| `scripts/` | `setup.sh`, backlog CLI, traceability (`trace.mjs`), `project.yaml` validator, licence check, config reader, health check, with tests |
| `docs/` | `prd.md` (Tech Lead), backlog and board, task briefs, traceability, sprint reviews, `metrics.md` (DORA metrics, interventions, token cost), `ai-usage-policy.md`, and the project docs agents write |

## Maintaining this template

- Change the template like any project: a feature branch, a PR into `development`, then a release PR into `main`. New projects copy only `main`.
- `IMPLEMENTATION_PLAN.md` and this README are template-only. They're listed in `.template-only`: `/setup-project` deletes the plan from new projects and replaces this README with a project README.
- Improvements found while running a project come back here as PRs. GitHub copies a template only once, so existing projects pull updates in themselves, on a branch with a PR to their `development`:
  ```bash
  git remote add template https://github.com/mendimci/ai-agents-development-team-template.git
  git fetch template && git merge template/main --allow-unrelated-histories
  ```
  `--allow-unrelated-histories` is needed only the first time. When resolving conflicts, keep the project's own README and `project.yaml`, and keep the template-only files deleted.
