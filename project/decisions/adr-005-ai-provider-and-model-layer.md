---
status: proposed   # proposed | accepted | superseded
date: 2026-11-10
---
# ADR-005: OpenAI with EU data residency behind a provider-agnostic model layer

## Context
PRD 4.6 makes OpenAI the final AI provider, with EU data residency and no training on AIAD data. The model layer stays provider-agnostic. Azure OpenAI in an EU region is the fallback (OQ-09). The Tech Lead decided that the project produces no DPA with the AI provider. Facts checked on 2026-11-10 (OpenAI pricing page): regional-processing endpoints cost a 10% uplift for models released on or after 2026-03-05. EU residency needs an approved, new API project in the Europe region (`eu.api.openai.com`); existing projects cannot be converted; not every API surface and model is available in the region. Requirements served: REQ-021, REQ-035, REQ-037, REQ-038, REQ-047, REQ-059, REQ-060, REQ-079, REQ-081.

## Decision
- One internal interface `ModelProvider` with three functions: `chat(messages, tools, stream)`, `embed(texts)`, `count_cost(usage)`. Two adapters: `openai` (base URL `https://eu.api.openai.com/v1`) and `azure_openai` (EU region, e.g. Sweden Central or Germany West Central). The setting `AI_PROVIDER` selects the adapter; agent tools never import a provider SDK (REQ-079).
- Use only stateless calls (Chat Completions or Responses with `store=false`). No Assistants, file storage or vector stores at the provider.
- Model roles, configured by environment variable: `AI_CHAT_MODEL` (agent), `AI_SMALL_MODEL` (column mapping, link suggestions), `AI_EMBEDDING_MODEL` (`text-embedding-3-small`, 1536 dimensions). The Sprint 2 evaluation set picks the chat model among the models that the EU project offers.
- A price table per model in configuration feeds the cost per step in the audit log (REQ-055, REQ-059), including the regional uplift.
- **OQ-09:** The Tech Lead confirms EU eligibility before the first real embedding run in Sprint 1. If it is not confirmed, embeddings and chat use Azure OpenAI EU. No call goes to a non-EU endpoint.

## Alternatives considered
| Option | Pros | Cons |
| --- | --- | --- |
| **OpenAI EU project behind own interface (chosen, PRD)** | PRD decision; newest models; simple SDK | Eligibility approval needed; 10% uplift; EU model list may lag |
| Azure OpenAI in an EU region only | EU processing contract under the Microsoft agreement; Entra already used | Model versions arrive later; quota requests; Azure subscription needed |
| LiteLLM or LangChain model wrappers as the abstraction | Many providers at once | Extra dependency and surface; we need two providers only; cost accounting stays our job anyway |

## Consequences
- Switching the provider needs configuration only. A contract test runs the agent tools against both adapters with a fake transport.
- Changing the embedding model or provider re-embeds the index (cheap: a few USD, see `docs/architecture.md` cost estimate).
- The per-tenant caps and the fair share (REQ-060, REQ-081) sit in front of the provider interface, so they apply to both adapters.
