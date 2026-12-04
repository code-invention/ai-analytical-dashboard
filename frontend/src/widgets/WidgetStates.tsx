import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { widgetStrings as s } from '@/strings';

export function EmptyWidget({ notConnected = false }: { notConnected?: boolean }) {
  return (
    <EmptyState
      compact
      headingLevel={3}
      title={s.emptyTitle}
      description={notConnected ? `${s.emptyDescription} ${s.notConnected}` : s.emptyDescription}
    />
  );
}

export function ErrorWidget({ onRetry }: { onRetry?: () => void }) {
  return <ErrorState title={s.errorTitle} description={s.errorDescription} onRetry={onRetry} />;
}

// A skeleton of the widget type: a stat, a chart or a table.
export function LoadingWidget({ type }: { type: 'kpi' | 'line' | 'bar' | 'table' }) {
  return (
    <div aria-busy="true" role="status">
      <span className="sr-only">{s.loading}</span>
      {type === 'kpi' ? (
        <div className="flex flex-col gap-2">
          <Skeleton className="h-9 w-1/3" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      ) : type === 'table' ? (
        <div className="flex flex-col gap-2">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-11 w-full" />
          ))}
        </div>
      ) : (
        <Skeleton className="h-64 w-full" />
      )}
    </div>
  );
}
