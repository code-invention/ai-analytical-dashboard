import { Skeleton } from '@/components/ui/skeleton';
import { hasSourceLogo, SourceLogo } from '@/features/data-sources/SourceLogo';
import { MetricMark } from '@/widgets/MetricMark';
import type { Metric } from './api';
import { metricCatalogStrings as t } from './strings';

const th = 'h-9.5 px-5 font-mono text-overline uppercase text-text-muted';

export function MetricTableSkeleton() {
  return (
    <div aria-busy="true" className="flex flex-col">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: 4 }, (_, i) => (
        <div key={i} className="flex items-center gap-4 border-b border-border-subtle px-5 py-4 last:border-b-0">
          <Skeleton className="size-9 shrink-0" />
          <Skeleton className="h-4 w-36" />
          <Skeleton className="h-4 w-20" />
          <Skeleton className="h-4 flex-1" />
        </div>
      ))}
    </div>
  );
}

// Read only: nobody drafts or approves a definition (Tech Lead, 2026-12-15).
export function MetricTable({ metrics, caption }: { metrics: Metric[]; caption: string }) {
  if (metrics.length === 0) return <p className="p-5 text-body text-text-muted">{t.empty}</p>;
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
          <tr key={m.key} className="border-b border-border-subtle transition-colors last:border-b-0 hover:bg-bg-subtle">
            <th scope="row" className="w-72 whitespace-nowrap px-5 py-4 text-subhead text-text-primary">
              <span className="flex items-center gap-3">
                <MetricMark metric={m.key} size="md" />
                {m.title}
              </span>
            </th>
            <td className="w-48 whitespace-nowrap px-5 py-4">
              <span className="inline-flex items-center gap-2 text-label text-text-primary">
                {hasSourceLogo(m.source) && <SourceLogo source={m.source} size="sm" />}
                {t.source(m.source)}
              </span>
            </td>
            <td className="px-5 py-4 text-text-secondary">{m.definitionText}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
