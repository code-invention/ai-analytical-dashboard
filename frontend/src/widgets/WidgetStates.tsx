import { Inbox } from 'lucide-react';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { widgetStrings as s } from '@/strings';

export function EmptyWidget({ notConnected = false }: { notConnected?: boolean }) {
  return (
    <EmptyState
      compact
      headingLevel={3}
      icon={<Inbox className="size-5" strokeWidth={1.75} />}
      title={s.emptyTitle}
      description={notConnected ? `${s.emptyDescription} ${s.notConnected}` : s.emptyDescription}
    />
  );
}

export function ErrorWidget({ onRetry }: { onRetry?: () => void }) {
  return <ErrorState title={s.errorTitle} description={s.errorDescription} onRetry={onRetry} />;
}

// The widths of the skeleton bars of a ranked chart: a falling row of values.
const BAR_WIDTHS = ['w-11/12', 'w-9/12', 'w-8/12', 'w-6/12', 'w-5/12', 'w-3/12'];

// The widths of the name lines of a table skeleton: uneven, like real names.
const NAME_WIDTHS = ['w-40', 'w-28', 'w-36', 'w-24', 'w-32'];

// A skeleton of the widget type: a figure, a ranked chart, a table or a plot area.
export function LoadingWidget({ type }: { type: 'kpi' | 'line' | 'bar' | 'table' | 'area' | 'donut' }) {
  return (
    <div aria-busy="true" role="status">
      <span className="sr-only">{s.loading}</span>
      {type === 'kpi' ? (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-11 w-2/5" />
          <Skeleton className="h-4 w-1/3" />
        </div>
      ) : type === 'table' ? (
        <div className="overflow-hidden rounded-lg border border-border-subtle">
          <div className="flex h-9.5 items-center justify-between bg-bg-subtle px-4">
            <Skeleton className="h-2.5 w-20" />
            <Skeleton className="h-2.5 w-14" />
          </div>
          {NAME_WIDTHS.map((width) => (
            <div key={width} className="flex h-11 items-center gap-3 border-t border-border-subtle px-4">
              <Skeleton className="size-6 shrink-0" />
              <Skeleton className={`h-3 ${width}`} />
              <Skeleton className="ml-auto h-3 w-12 shrink-0" />
            </div>
          ))}
        </div>
      ) : type === 'bar' ? (
        <div className="flex flex-col gap-5 py-2">
          {BAR_WIDTHS.map((width) => (
            <div key={width} className="flex items-center gap-4">
              <Skeleton className="h-3 w-32 shrink-0" />
              <Skeleton className={`h-3 ${width}`} />
            </div>
          ))}
        </div>
      ) : (
        <Skeleton className="h-64 w-full" />
      )}
    </div>
  );
}
