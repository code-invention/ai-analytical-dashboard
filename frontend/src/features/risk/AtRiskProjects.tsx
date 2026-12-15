import { ErrorState } from '@/components/ui/error-state';
import { Card, CardHeader } from '@/components/ui/card';
import { strings } from '@/strings';
import { useActiveTenantId, useAtRisk } from './api';
import { AtRiskBadge } from './AtRiskBadge';
import { riskStrings as s } from './strings';

// The list on the Management Overview: every flagged project with its rules.
export function AtRiskProjects() {
  const q = useAtRisk(useActiveTenantId());
  return (
    <section aria-label={s.listLabel} className="mt-6">
      <Card>
        <CardHeader title={s.listTitle} headingLevel={2} />
        {q.isPending && <p role="status" className="text-body text-text-muted">{strings.loading}</p>}
        {q.isError && <ErrorState title={s.listLoadFailed} retryLabel={s.retry} onRetry={() => void q.refetch()} />}
        {q.data && q.data.length === 0 && <p className="text-body text-text-muted">{s.listEmpty}</p>}
        {q.data && q.data.length > 0 && (
          <ul className="divide-y divide-border-subtle">
            {q.data.map((p) => (
              <li key={p.projectId} className="py-3 first:pt-0 last:pb-0">
                <p className="mb-1 text-label text-text-primary">{p.projectName}</p>
                <AtRiskBadge project={p} />
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}
