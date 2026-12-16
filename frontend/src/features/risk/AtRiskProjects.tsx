import { ShieldCheck } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { ErrorState } from '@/components/ui/error-state';
import { Card, CardHeader } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { Initials } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { strings } from '@/strings';
import { useActiveTenantId, useAtRisk } from './api';
import { AtRiskBadge } from './AtRiskBadge';
import { riskStrings as s } from './strings';

// The list on the Management Overview: every flagged project with its rules.
export function AtRiskProjects() {
  const q = useAtRisk(useActiveTenantId());
  return (
    <section aria-label={s.listLabel} className="mt-5">
      <Card>
        <CardHeader
          title={s.listTitle}
          headingLevel={2}
          actions={q.data && q.data.length > 0 ? <Badge kind="count">{q.data.length}</Badge> : undefined}
        />
        {q.isPending && (
          <div role="status" className="grid grid-cols-2 gap-4">
            <span className="sr-only">{strings.loading}</span>
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        )}
        {q.isError && <ErrorState title={s.listLoadFailed} retryLabel={s.retry} onRetry={() => void q.refetch()} />}
        {q.data && q.data.length === 0 && (
          <EmptyState compact icon={<ShieldCheck className="size-5" strokeWidth={1.75} />} title={s.listEmpty} />
        )}
        {q.data && q.data.length > 0 && (
          <ul className="grid grid-cols-2 gap-4">
            {q.data.map((p) => (
              <li key={p.projectId} className="rounded-lg border border-border-default bg-bg-subtle/60 p-4">
                <div className="mb-3 flex items-center gap-2.5">
                  <Initials name={p.projectName} size="md" shape="square" />
                  <p className="min-w-0 truncate text-subhead text-text-primary">{p.projectName}</p>
                </div>
                <AtRiskBadge project={p} />
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}
