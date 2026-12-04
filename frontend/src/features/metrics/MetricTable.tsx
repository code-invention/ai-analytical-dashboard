import { metricLabel } from '@/strings';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';
import type { MetricSummary } from './api';
import { metricCatalogStrings as t } from './strings';

const th = 'px-4 py-2 text-overline uppercase text-text-muted';
const mono = 'font-mono text-code text-text-secondary';

export function StatusBadge({ status }: { status: 'draft' | 'approved' }) {
  return status === 'approved' ? (
    <Badge status="success">{t.badgeApproved}</Badge>
  ) : (
    <Badge status="warning">{t.badgeDraft}</Badge>
  );
}

export function MetricTableSkeleton() {
  return (
    <div aria-busy="true" className="flex flex-col gap-3 p-4">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: 6 }, (_, i) => (
        <Skeleton key={i} className="h-6 w-full" />
      ))}
    </div>
  );
}

export function MetricTable({
  metrics,
  selected,
  onSelect,
  caption,
}: {
  metrics: MetricSummary[];
  selected: string | null;
  onSelect: (key: string) => void;
  caption: string;
}) {
  if (metrics.length === 0) return <p className="p-4 text-body text-text-muted">{t.emptyFilter}</p>;
  return (
    <table className="w-full text-left text-body">
      <caption className="sr-only">{caption}</caption>
      <thead className="border-b border-border-default bg-bg-subtle">
        <tr>
          <th scope="col" className={th}>
            {t.colMetric}
          </th>
          <th scope="col" className={th}>
            {t.colKey}
          </th>
          <th scope="col" className={cn(th, 'text-right')}>
            {t.colVersion}
          </th>
          <th scope="col" className={th}>
            {t.colStatus}
          </th>
          <th scope="col" className={cn(th, 'text-right')}>
            {t.colApproved}
          </th>
        </tr>
      </thead>
      <tbody>
        {metrics.map((m) => {
          const isSelected = selected === m.key;
          return (
            <tr
              key={m.key}
              onClick={() => onSelect(m.key)}
              className={cn(
                'cursor-pointer border-b border-border-default last:border-b-0 hover:bg-bg-subtle',
                isSelected && 'bg-bg-brand-subtle hover:bg-bg-brand-subtle',
              )}
            >
              <td className="px-4 py-3">
                <button
                  type="button"
                  aria-pressed={isSelected}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelect(m.key);
                  }}
                  className="text-left text-label text-text-primary"
                >
                  {metricLabel(m.key)}
                </button>
              </td>
              <td className={cn('px-4 py-3', mono)}>{m.key}</td>
              <td className={cn('px-4 py-3 text-right', mono)}>{m.version ?? m.latestVersion ?? '–'}</td>
              <td className="px-4 py-3">
                <StatusBadge status={m.definition_status} />
              </td>
              <td className={cn('px-4 py-3 text-right', mono)}>{m.approvedAt ? m.approvedAt.slice(0, 10) : '–'}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
