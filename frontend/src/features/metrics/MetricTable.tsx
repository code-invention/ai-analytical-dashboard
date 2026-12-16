import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import type { Metric } from './api';
import { metricCatalogStrings as t } from './strings';

const th = 'px-4 py-2 text-overline uppercase text-text-muted';

export function MetricTableSkeleton() {
  return (
    <div aria-busy="true" className="flex flex-col gap-3 p-4">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: 3 }, (_, i) => (
        <Skeleton key={i} className="h-6 w-full" />
      ))}
    </div>
  );
}

// Read only: nobody drafts or approves a definition (Tech Lead, 2026-12-15).
export function MetricTable({ metrics, caption }: { metrics: Metric[]; caption: string }) {
  if (metrics.length === 0) return <p className="p-4 text-body text-text-muted">{t.empty}</p>;
  return (
    <table className="w-full text-left text-body">
      <caption className="sr-only">{caption}</caption>
      <thead className="border-b border-border-default bg-bg-subtle">
        <tr>
          <th scope="col" className={th}>
            {t.colMetric}
          </th>
          <th scope="col" className={th}>
            {t.colSource}
          </th>
          <th scope="col" className={th}>
            {t.colDefinition}
          </th>
        </tr>
      </thead>
      <tbody>
        {metrics.map((m) => (
          <tr key={m.key} className="border-b border-border-default align-top last:border-b-0">
            <th scope="row" className="whitespace-nowrap px-4 py-3 text-label font-medium text-text-primary">
              {m.title}
            </th>
            <td className="px-4 py-3">
              <Badge kind="tag">{t.source(m.source)}</Badge>
            </td>
            <td className="px-4 py-3 text-text-secondary">{m.definitionText}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
