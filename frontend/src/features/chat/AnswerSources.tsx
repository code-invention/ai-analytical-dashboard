import type { ReactNode } from 'react';
import { Badge } from '@/components/ui/badge';
import { chatStrings as s } from './strings';

interface Metric {
  label: string;
  version: string | null;
  draft: boolean;
}
interface Freshness {
  label: string;
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null;
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const text = (v: unknown): string | null => (v === null || v === undefined || v === '' ? null : String(v));
const parsed = (v: unknown): Date | null => {
  const raw = text(v);
  const date = raw ? new Date(raw) : null;
  return date && !Number.isNaN(date.getTime()) ? date : null;
};

function ago(date: Date): string {
  const minutes = Math.max(0, Math.round((Date.now() - date.getTime()) / 60000));
  if (minutes < 1) return s.ago.now;
  if (minutes < 60) return s.ago.minutes(minutes);
  if (minutes < 60 * 24) return s.ago.hours(Math.round(minutes / 60));
  return s.ago.days(Math.round(minutes / (60 * 24)));
}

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
    const uploaded = parsed(value.uploadedAt);
    return { label: uploaded ? `${dataset} · ${s.uploaded} ${ago(uploaded)}` : dataset };
  }
  const source = text(value.source);
  if (!source) return null;
  const synced = parsed(value.lastSuccessAt);
  return { label: `${source.toUpperCase()} · ${synced ? ago(synced) : s.neverSynced}` };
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

// Sources under an answer as numbered chips, queries and tool calls behind a native details (REQ-036).
// The sources event is untrusted: parse what is usable and skip the rest.
export function AnswerSources({ sources }: { sources: unknown }) {
  const v = isRecord(sources) ? sources : {};
  const metrics = list(v.metrics).flatMap((m) => parseMetric(m) ?? []);
  const freshness = list(v.freshness).flatMap((f) => parseFreshness(f) ?? []);
  const queries = strings(v.queries);
  const toolCalls = strings(v.toolCalls);
  if (!metrics.length && !freshness.length && !queries.length && !toolCalls.length) return null;
  const chips = [
    ...metrics.map((m) => ({ text: m.version ? `${m.label} v${m.version}` : m.label, draft: m.draft })),
    ...freshness.map((f) => ({ text: f.label, draft: false })),
  ];
  return (
    <div className="mt-2 flex flex-col gap-2">
      <p className="text-label text-text-secondary">{s.sources}</p>
      {chips.length > 0 && (
        <ul aria-label={s.sources} className="flex flex-wrap gap-2">
          {chips.map((chip, i) => (
            <li key={i}>
              <Badge kind="tag">
                <span className="font-mono">{i + 1}</span>
                {chip.text}
                {chip.draft && <span className="text-warning-fg">{s.draftTag}</span>}
              </Badge>
            </li>
          ))}
        </ul>
      )}
      {(queries.length > 0 || toolCalls.length > 0) && (
        <details className="rounded-md border border-border-subtle p-2">
          <summary className="cursor-pointer text-label text-text-secondary">{s.showDetails}</summary>
          {queries.length > 0 && (
            <Group title={s.sourcesQueries}>
              <ul className="flex flex-col gap-2">
                {queries.map((q, i) => (
                  <li key={i}>
                    <pre className="overflow-x-auto rounded-md bg-bg-subtle p-3">
                      <code className="font-mono text-code">{q}</code>
                    </pre>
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
      )}
    </div>
  );
}
