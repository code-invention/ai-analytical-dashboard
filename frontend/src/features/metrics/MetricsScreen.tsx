import { useState } from 'react';
import { useMe, hasNoAccess } from '@/api/me';
import { metricStrings as s } from '@/strings';
import { PageHeader } from '@/components/shell/PageHeader';
import { Card } from '@/components/ui/card';
import { ErrorState } from '@/components/ui/error-state';
import { SegmentedControl } from '@/components/ui/segmented-control';
import { ApiError, useMetrics } from './api';
import { MetricDetail } from './MetricDetail';
import { MetricTable, MetricTableSkeleton } from './MetricTable';
import { metricCatalogStrings as t } from './strings';

type Filter = 'all' | 'approved' | 'draft';

const filterOptions = [
  { value: 'all', label: t.filterAll },
  { value: 'approved', label: t.filterApproved },
  { value: 'draft', label: t.filterDraft },
];

export function MetricsScreen() {
  const me = useMe();
  const metrics = useMetrics();
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  const roles = user?.roles ?? [];

  if (metrics.isPending) {
    return (
      <>
        <PageHeader title={s.title} />
        <Card className="p-0">
          <MetricTableSkeleton />
        </Card>
      </>
    );
  }
  if (metrics.isError) {
    const denied = metrics.error instanceof ApiError && metrics.error.status === 403;
    return (
      <>
        <PageHeader title={s.title} />
        <ErrorState title={denied ? s.forbidden : s.loadFailed} onRetry={() => void metrics.refetch()} />
      </>
    );
  }
  const drafts = metrics.data.filter((m) => m.definition_status === 'draft').length;
  const shown = metrics.data.filter((m) => filter === 'all' || m.definition_status === filter);
  return (
    <>
      <PageHeader title={s.title} meta={t.count(metrics.data.length, drafts)} />
      <div className="grid grid-cols-3 items-start gap-6">
        <div className="col-span-2">
          <div className="mb-3">
            <SegmentedControl
              aria-label={t.filterLabel}
              options={filterOptions}
              value={filter}
              onChange={(v) => setFilter(v as Filter)}
            />
          </div>
          <Card className="overflow-hidden p-0">
            <MetricTable metrics={shown} selected={selected} onSelect={setSelected} caption={s.listLabel} />
          </Card>
        </div>
        <div>
          {selected && shown.some((m) => m.key === selected) ? (
            <MetricDetail
              key={selected}
              metricKey={selected}
              isAdmin={roles.includes('admin')}
              isManagement={roles.includes('management')}
              userId={user?.userId ?? ''}
            />
          ) : (
            <Card>
              <p className="text-body text-text-muted">{s.selectPrompt}</p>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
