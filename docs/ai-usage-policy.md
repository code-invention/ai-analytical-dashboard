# AI usage policy

How Code-invention uses AI to build this project. It's part of the handover pack and can be shared with the client.
Project-specific values (client, data rules, Tech Lead) come from `project/project.yaml`.

## 1. Approved tools and models
- **Only Anthropic Claude** is used for AI-driven development:
  - **Claude Code** (CLI and VS Code extension) runs the delivery agents defined in `.claude/agents/`.
  - **claude-code-action** in GitHub Actions reviews pull requests (`.github/workflows/claude.yml`).
- **Models:** Claude Opus, Sonnet and Haiku, as set per agent in `.claude/agents/*.md`: planning and review on Opus, building on Sonnet, documentation on Haiku.
- No other AI coding tools, assistants or models are used on this project. Adding one requires an ADR approved by the Tech Lead and an update to this policy.
- This policy covers the development tools only. The product's own runtime AI is a separate choice: AIAD uses OpenAI (API with EU data residency and a DPA), as stated in `docs/prd.md` and recorded in an ADR during the Architecture phase.
- Access runs through Code-invention's Claude subscription. No personal accounts.
- For client work, use a commercial plan (Claude Team or Enterprise), whose terms exclude training on customer content. On any other plan, the account's setting that allows chats to be used for model training must be off. Section 5 promises this.

## 2. Client data
- By default agents work only with the PRD, the code and **synthetic test data** (`data_rules.client_data_allowed: false`).
- Real client data (production data, personal data, client documents beyond the PRD) is shown to agents only if the client agreed in writing and the Tech Lead set `client_data_allowed: true`. Even then:
  - use the minimum needed, masked or pseudonymised where possible
  - never copy it into the repo, prompts, logs, tickets or test fixtures
  - personal data stays in the EU by default (see CLAUDE.md > Security and data)
- Agents never access production systems. Production deploys run only through the gated `deploy-prod` workflow.

## 3. Secrets
- Secrets live only in GitHub or Azure environment secrets, never in code, prompts, logs, tickets or chat.
- Tokens are per project and narrowly scoped (read-only where possible), and rotated at handover.
- Guard hooks block committing anything that looks like a secret. A secret pasted into a chat is treated as leaked and revoked.

## 4. Human accountability
- The **Tech Lead** named in `project/project.yaml` is accountable for everything delivered. They:
  - approve every gate (scope, architecture, plan, release) in `project/decisions/`
  - approve every `risk:high` pull request (auth, payments, personal data, data migrations, infrastructure, production config) before it merges
  - approve every production deploy in GitHub
- AI agents propose and implement. They never approve their own gates, merge high-risk changes, or deploy to production.
- Every change is traceable: requirement (`REQ-xxx`) → task brief → pull request → review → tests (`docs/traceability.md`).

## 5. Contract clause template (for client agreements)
> Draft for legal review before use.

> **Use of AI-assisted development.** Code-invention may use AI-assisted software development tools, limited to Anthropic Claude (Claude Code and its GitHub integration), to analyse requirements, write code, tests and documentation, and review changes. All AI-generated work is reviewed under Code-invention's quality process and approved by a named Code-invention Technical Lead, who remains accountable for the deliverables. Client confidential information and personal data will not be provided to AI tools unless the Client has given prior written consent, and then only to the extent necessary, in accordance with the Data Processing Agreement. Code-invention will not use Client data to train AI models. On request, Code-invention will provide a record of which deliverables were produced with AI assistance and who approved them.

## 6. Review
The Tech Lead reviews this policy at project start and at handover; Code-invention reviews the template version yearly.
