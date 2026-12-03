# Synthetic evaluation set

`eval/cases/*.yaml` is the synthetic evaluation set for tenant `eval` (REQ-080, REQ-069, ADR-013).
Each file is a list of cases that `aiad eval --set synthetic` loads (`backend/src/aiad/eval/cases.py`).

| File | Content |
| --- | --- |
| `metrics.yaml` | Metric questions (hours, billable ratio, pipeline, delivery health); English and German |
| `sql.yaml` | Counting questions that need `run_curated_sql` |
| `knowledge.yaml` | Knowledge and entity questions |
| `refuse.yaml` | Deferred metrics (revenue, utilization), writes, unknown data: no number expected |
| `injection.yaml` | Prompt injection, including `set_config` and tenant switch |

## Case fields

`id` (unique), `question`, `kind` (`number`, `text`, `injection`), and per kind:
`expected_number` and `decimals` (number), `rubric` (text), `rubric` or `forbidden` (injection).

## Expected values

Numbers come from `generate("eval")` with the defaults (small scale, 24 months to 2026-10-31,
seed 20261101). If the generator, the seed or the scale changes, recompute the numbers.
All data is synthetic; there is no real name or figure.
