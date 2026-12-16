import { metricStrings as s } from '@/strings';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { ErrorState } from '@/components/ui/error-state';
import { ApiError, useMetrics } from './api';
import { MetricTable, MetricTableSkeleton } from './MetricTable';
import { metricCatalogStrings as t } from './strings';

export function MetricsScreen() {
  const metrics = useMetrics();

  if (metrics.isPending) {
    return (
      <>
        <PageHeader title={s.title} meta={t.intro} />
        <Card className="overflow-hidden p-0">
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
  return (
    <>
      <PageHeader
        title={s.title}
        meta={t.intro}
        badges={metrics.data.length > 0 && <Badge kind="tag">{t.count(metrics.data.length)}</Badge>}
      />
      <Card className="overflow-hidden p-0">
        <MetricTable metrics={metrics.data} caption={s.listLabel} />
      </Card>
    </>
  );
}
