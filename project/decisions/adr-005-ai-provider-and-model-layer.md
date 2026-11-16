---
status: accepted   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-005: OpenAI API behind a provider-agnostic model layer

## Context
PRD 4.6 makes OpenAI the final AI provider, with EU data residency and no training on AIAD data. The model layer stays provider-agnostic. Azure OpenAI in an EU region is the fallback (OQ-09). The Tech Lead decided that the project produces no DPA with the AI provider. Facts checked on 2026-11-10 (OpenAI pricing page): regional-processing endpoints cost a 10% uplift for models released on or after 2026-03-05. EU residency needs an approved, new API project in the Europe region (`eu.api.openai.com`); existing projects cannot be converted; not every API surface and model is available in the region. At Gate 2 the Tech Lead decided to use the standard OpenAI API now, with no EU project request (Tech Lead decision at Gate 2, 2026-11-10, decision 9). The Tech Lead changed this on 2026-11-16: see the amendment below. Requirements served: REQ-021, REQ-035, REQ-037, REQ-038, REQ-047, REQ-059, REQ-060, REQ-079, REQ-081.

## Decision
- One internal interface `ModelProvider` with three functions: `chat(messages, tools, stream)`, `embed(texts)`, `count_cost(usage)`. Two adapters: `openai` (base URL from `OPENAI_BASE_URL`, a required setting with no default; the value is the EU endpoint `https://eu.api.openai.com/v1` (2026-11-16 amendment); the app fails fast at start-up if the setting is missing) and `azure_openai` (EU region, e.g. Sweden Central or Germany West Central). The setting `AI_PROVIDER` selects the adapter; agent tools never import a provider SDK (REQ-079).
- Use only stateless calls (Chat Completions or Responses with `store=false`). No Assistants, file storage or vector stores at the provider.
- Model roles, configured by environment variable: `AI_CHAT_MODEL` (agent), `AI_SMALL_MODEL` (column mapping, link suggestions), `AI_EMBEDDING_MODEL` (`text-embedding-3-small`, 1536 dimensions). The Sprint 2 evaluation set picks the chat model.
- A price table per model in configuration feeds the cost per step in the audit log (REQ-055, REQ-059), including the regional uplift for the EU projects (2026-11-16 amendment).
- **OQ-09 (answered at Gate 2, 2026-11-10; superseded by the 2026-11-16 amendment):** embeddings and chat use the standard OpenAI API from Sprint 1. No EU project request is needed. Now: embeddings and chat use OpenAI EU projects in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216).

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| Standard OpenAI API behind own interface (chosen at Gate 2; superseded 2026-11-16) | No approval needed; all models; no uplift; simple SDK | AI processing is not EU-only |
| **OpenAI EU project behind own interface (PRD; chosen 2026-11-16, amendment)** | EU processing | Eligibility approval needed; 10% uplift; EU model list may lag |
| Azure OpenAI in an EU region only | EU processing contract under the Microsoft agreement; Entra already used | Model versions arrive later; quota requests; Azure subscription needed |
| LiteLLM or LangChain model wrappers as the abstraction | Many providers at once | Extra dependency and surface; we need two providers only; cost accounting stays our job anyway |

## Consequences
- Switching the provider needs configuration only. A contract test runs the agent tools against both adapters with a fake transport.
- Changing the embedding model or provider re-embeds the index (cheap: a few USD, see `docs/architecture.md` cost estimate).
- The per-tenant caps and the fair share (REQ-060, REQ-081) sit in front of the provider interface, so they apply to both adapters.
- Superseded on 2026-11-16 (see the amendment): the standard OpenAI API processes model inputs (question text, tool results with names and hours) outside the EU. This is a Tech Lead decision (Gate 2 decision 9) and an accepted exception to the CLAUDE.md EU-residency rule. The calls are stateless (`store=false`), and the API does not train on the data.

## Amendment (2026-11-16): OpenAI EU projects
**Tech Lead decision (2026-11-16), changes Gate 2 decision 9.** IT Operations set up two OpenAI projects with Europe as the data and inference residency region: "AIAD Dev" and "AIAD Staging". Each has its own service-account key and a monthly budget; the keys and `OPENAI_PROJECT_ID` are only in the environment's `.env` (ADR-009). The Tech Lead keeps the EU set-up instead of the standard API.
- `OPENAI_BASE_URL` is `https://eu.api.openai.com/v1` in every environment; Dev and Staging now, Production before Gate 4 (AIAD-216). EU projects must call the EU endpoint. The setting is required and has no default. The adapter reads the URL from configuration and never hard-codes a host. The app fails fast at start-up if the setting is missing.
- Only endpoints and models that OpenAI lists as eligible for EU residency may be used. The model-layer task (AIAD-144) checks the current list, and the Sprint 2 evaluation picks the chat model from that list only. If a needed model is not eligible, the fallback stays Azure OpenAI in an EU region (configuration change).
- EU projects are billed at 1.1 times the global rate for models released on or after 2026-03-05. `AI_PRICE_TABLE` includes the uplift, so the cost per step and the caps (REQ-055, REQ-059, REQ-060) stay correct.
- Production gets its own EU project before Gate 4 (AIAD-216).
- The consequence "processes model inputs outside the EU" above no longer applies: AI processing stays in the EU region, and the exception to the CLAUDE.md EU-residency rule is closed.
