import { useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import type { WidgetSpec } from '@/generated/widget-spec';
import { toQueryResult, type ApiQueryResult } from '@/widgets/query-result';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { chatStrings as s } from './strings';

const TYPES = ['kpi', 'line', 'bar', 'table', 'area', 'donut'];

// The stream event is untrusted: a bad spec must show a message, not crash the panel.
export function asSpec(value: unknown): WidgetSpec | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  const validQuery = typeof v.query === 'object' && v.query !== null;
  return typeof v.type === 'string' && TYPES.includes(v.type) && typeof v.title === 'string' && validQuery
    ? (value as WidgetSpec)
    : null;
}

function Data({ spec }: { spec: WidgetSpec }) {
  const result = useQuery({
    queryKey: ['chat', 'widget', spec],
    queryFn: async () => {
      const { results } = await apiJson<{ results: ApiQueryResult[] }>('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ items: [{ widgetId: 'chat', query: spec.query }] }),
      });
      const first = results[0];
      if (!first) throw new Error('empty result');
      return toQueryResult(first);
    },
    retry: false,
  });
  if (result.isPending) return <p role="status">{s.widgetLoading}</p>;
  if (result.isError) return <p role="alert">{s.widgetFailed}</p>;
  return <WidgetRenderer spec={spec} data={result.data} />;
}

export function ChatWidget({ spec }: { spec: unknown }) {
  const valid = asSpec(spec);
  return valid ? <Data spec={valid} /> : <p role="alert">{s.widgetInvalid}</p>;
}
