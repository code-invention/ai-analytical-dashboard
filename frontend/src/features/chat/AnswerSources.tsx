import type { ReactNode } from 'react';
import { chatStrings as s } from './strings';

interface Metric {
  label: string;
  version: string | null;
  draft: boolean;
}
interface Freshness {
  label: string;
  note: string;
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null;
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const text = (v: unknown): string | null => (v === null || v === undefined || v === '' ? null : String(v));
const when = (v: unknown): string | null => {
  const raw = text(v);
  const date = raw ? new Date(raw) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleString() : null;
};

function parseMetric(value: unknown): Metric | null {
  if (typeof value === 'string') return { label: value, version: null, draft: false };
  if (!isRecord(value)) return null;
  const label = text(value.key ?? value.name ?? value.metric);
  if (!label) return null;
  return {
    label,
    version: text(value.version ?? value.definitionVersion),
    draft: value.draft === true || value.draftDefinition === true,
  };
}

// Freshness is a source sync time, or a dataset name with its upload date (REQ-049).
function parseFreshness(value: unknown): Freshness | null {
  if (!isRecord(value)) return null;
  const dataset = text(value.dataset ?? value.datasetName);
  if (dataset) {
    const uploaded = when(value.uploadedAt);
    return {
      label: dataset,
      note: uploaded ? s.datasetUploaded(uploaded) : '',
    };
  }
  const source = text(value.source);
  if (!source) return null;
  const synced = when(value.lastSuccessAt);
  return { label: source, note: synced ? s.syncedAt(synced) : s.neverSynced };
}

const strings = (v: unknown): string[] => list(v).filter((x): x is string => typeof x === 'string');

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-2">
      <p className="text-label text-text-secondary">{title}</p>
      {children}
    </section>
  );
}

// Expandable list under an answer: metrics with definition version, freshness, queries, tool calls (REQ-036).
// The sources event is untrusted: parse what is usable and skip the rest.
export function AnswerSources({ sources }: { sources: unknown }) {
  const v = isRecord(sources) ? sources : {};
  const metrics = list(v.metrics).flatMap((m) => parseMetric(m) ?? []);
  const freshness = list(v.freshness).flatMap((f) => parseFreshness(f) ?? []);
  const queries = strings(v.queries);
  const toolCalls = strings(v.toolCalls);
  if (!metrics.length && !freshness.length && !queries.length && !toolCalls.length) return null;
  return (
    <details className="mt-2 rounded-md border border-border-subtle p-2">
      <summary className="cursor-pointer text-label text-text-secondary">{s.sources}</summary>
      {metrics.length > 0 && (
        <Group title={s.sourcesMetrics}>
          <ul className="text-body">
            {metrics.map((m, i) => (
              <li key={i}>
                {m.label}
                {m.version && ` (${s.metricVersion(m.version)})`}
                {m.draft && ` (${s.draftDefinition})`}
              </li>
            ))}
          </ul>
        </Group>
      )}
      {freshness.length > 0 && (
        <Group title={s.sourcesFreshness}>
          <ul className="text-body">
            {freshness.map((f, i) => (
              <li key={i}>{f.note ? `${f.label}: ${f.note}` : f.label}</li>
            ))}
          </ul>
        </Group>
      )}
      {queries.length > 0 && (
        <Group title={s.sourcesQueries}>
          <ul>
            {queries.map((q, i) => (
              <li key={i}>
                <code className="whitespace-pre-wrap break-words text-body">{q}</code>
              </li>
            ))}
          </ul>
        </Group>
      )}
      {toolCalls.length > 0 && (
        <Group title={s.sourcesToolCalls}>
          <ul className="text-body">
            {toolCalls.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </Group>
      )}
    </details>
  );
}
