# AI usage policy

How Code-invention uses AI to build this project. It's part of the handover pack and can be shared with the client.
Project-specific values (client, data rules, Tech Lead) come from `project/project.yaml`.

## 1. Approved tools and models
- **Only Anthropic Claude** is used for AI-driven development:
  - **Claude Code** (CLI and VS Code extension) runs the delivery agents defined in `.claude/agents/`.
  - **claude-code-action** in GitHub Actions reviews pull requests (`.github/workflows/claude.yml`).
- **Models:** Claude Opus, Sonnet and Haiku, as set per agent in `.claude/agents/*.md`: planning and review on Opus, building on Sonnet, documentation on Haiku.
- No other AI coding tools, assistants or models are used on this project. Adding one requires an ADR approved by the Tech Lead and an update to this policy.
- This policy covers the development tools only. The product's own runtime AI is a separate choice. AIAD uses OpenAI EU projects (data and inference residency Europe) through the EU endpoint, with stateless calls (`store=false`). This applies to every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). The API does not train on AIAD data. The Tech Lead decided on 2026-11-10 that no DPA is made with the AI provider. Model inputs are processed in the EU (Tech Lead decision, 2026-11-16; ADR-005 amendment). Until 2026-11-16 the standard OpenAI API outside the EU was the decision. Azure OpenAI in an EU region is the fallback by configuration (ADR-005; `docs/prd.md` section 7).
- Access runs through Code-invention's Claude subscription. No personal accounts.
- For client work, use a commercial plan (Claude Team or Enterprise), whose terms exclude training on customer content. Code Invention uses the Claude Team plan (Tech Lead, 2026-11-12; AIAD-234 decision 5). On any other plan, the account's setting that allows chats to be used for model training must be off. Section 5 promises this.

## 2. Client data
- Tests, test fixtures, the CI evaluation set and E2E tests use **synthetic test data** only (ADR-008, REQ-078).
- Real source data (MOCO, Jira, TeamOS and HubSpot) is synced into Dev, Staging and Production. Code Invention data comes first; EW-Tec and futurebrains data only after their onboarding (REQ-085). The Tech Lead decided this on 2026-11-04. `data_rules.client_data_allowed: true` in `project/project.yaml` records it (ADR-008). No written client agreement is needed (Tech Lead decision, 2026-11-10; REQ-078).
- Delivery agents see real data only when the Tech Lead permits it for one task. The task brief in `docs/tasks/<KEY>.md` records the permission: date, scope and data (ADR-008). Even then:
  - use the minimum needed, masked or pseudonymised where possible
  - never copy it into the repo, logs, tickets or test fixtures; into prompts only within the per-task permission (ADR-008)
  - personal data stays in the EU by default (see CLAUDE.md > Engineering standards), with one exception: real data that an agent sees under the per-task permission goes to Anthropic through Claude Code (Tech Lead, 2026-11-12; ADR-008). The former exception for model inputs sent to the OpenAI API (ADR-005) is closed: AIAD uses OpenAI EU projects (Tech Lead, 2026-11-16; ADR-005 amendment)
- Agents never access production systems. Production deploys run only through the gated `deploy-prod` workflow.

## 3. Secrets
- App secrets live only in `/opt/stacks/aiad-<env>/.env` on the VM. IT Operations manages the file, with mode `600`. Each environment has its own values. Source credentials that Admins enter are stored encrypted in the database (ADR-009, REQ-070).
- Deploy keys (ADR-011, AIAD-111) live in GitHub repository secrets, one per environment: `AIAD_DEPLOY_KEY_DEV`, `AIAD_DEPLOY_KEY_STAGING` and `AIAD_DEPLOY_KEY_PROD`. GitHub Free has no environment secrets for private repositories (ADR-009, ADR-010). The other repository secrets are `AIAD_HOST` and `AIAD_KNOWN_HOSTS` (later `AIAD_PROD_HOST`, `AIAD_PROD_KNOWN_HOSTS` and `AIAD_PROD_URL`, ADR-009) and `CLAUDE_CODE_OAUTH_TOKEN` for the AI code review. Names appear in the repository; values never do.
- Secrets never appear in code, prompts, logs, tickets or chat.
- Tokens are per project and narrowly scoped (read-only where possible), and rotated at handover.
- Guard hooks block committing anything that looks like a secret. A secret pasted into a chat is treated as leaked and revoked.

## 4. Human accountability
- The **Tech Lead** named in `project/project.yaml` is accountable for everything delivered. They:
  - approve every gate (scope, architecture, plan, release) in `project/decisions/`
  - set the merge checklist that agents apply to every pull request, `risk:high` included (auth, payments, personal data, data migrations, infrastructure, production config), and read the Tech Lead checks that the reviews report; these checks are information and do not hold a merge (ADR-014, amended 2026-12-02 and 2026-12-03)
  - merge every release pull request into `main`, and every pull request that changes the team rules, `.claude/`, `project/decisions/`, the project configuration, `.mcp.json`, this policy, or the agent sandbox, hook, permission and secret-scan files (`.devcontainer/`, `.husky/`, `.claude.json`, `CLAUDE.local.md`, `AGENTS.md`, `.gitleaks.toml`, `.gitleaksignore`), or `scripts/`; these are the Tech Lead merge paths in the `code-host` skill
  - start every production deploy by hand with the `deploy-prod` workflow after Gate 4 (ADR-010)
- AI agents propose and implement. They merge other pull requests into `development` only after the merge checklist. They never approve their own gates, merge into `main`, or deploy to production.
- Every change is traceable: requirement (`REQ-xxx`) → task brief → pull request → review → tests (`docs/traceability.md`).

## 5. Contract clause template (for client agreements)
> Draft for legal review before use.

> **Use of AI-assisted development.** Code-invention may use AI-assisted software development tools, limited to Anthropic Claude (Claude Code and its GitHub integration), to analyse requirements, write code, tests and documentation, and review changes. All AI-generated work is reviewed under Code-invention's quality process and approved by a named Code-invention Technical Lead, who remains accountable for the deliverables. Client confidential information and personal data are provided to AI tools only when the Code-invention Technical Lead permits it for one specific task, only to the extent necessary, and the permission is recorded. Anthropic provides these tools and may process such data outside the EU. Code-invention will not use Client data to train AI models. On request, Code-invention will provide a record of which deliverables were produced with AI assistance and who approved them.

Project note (AIAD): no client consent of any kind is needed for AI tools (Tech Lead, 2026-11-12; ADR-008, REQ-078).

## 6. Review
The Tech Lead reviews this policy at project start and at handover; Code-invention reviews the template version yearly.
