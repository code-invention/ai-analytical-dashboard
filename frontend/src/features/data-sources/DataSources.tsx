import { Link } from '@tanstack/react-router';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { isReviewSource, useClientReview, useConnectors, useRetryImport, type Connector, type SourceId } from './api';
import { SourceCard } from './SourceCard';
import { StandardDashboardsNotice } from './StandardDashboardsNotice';
import { dataSourcesStrings as s } from './strings';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'hubspot'];

function ConnectedCard({ connector, tenantId }: { connector: Connector; tenantId: string }) {
  const { source } = connector;
  const reviewable = isReviewSource(source) && connector.status !== 'not_connected';
  const review = useClientReview(tenantId, isReviewSource(source) ? source : 'teamos', reviewable);
  const retry = useRetryImport(tenantId);
  return (
    <SourceCard
      connector={connector}
      reviewCount={reviewable ? review.data?.length : undefined}
      onRetry={() => retry.mutate(source)}
      retryPending={retry.isPending}
      retryFailed={retry.isError}
    />
  );
}

export function DataSources({ tenantId }: { tenantId: string }) {
  const connectors = useConnectors(tenantId);
  const cards = ORDER.flatMap((source) => connectors.data?.find((c) => c.source === source) ?? []);

  return (
    <>
      <PageHeader
        title={s.title}
        meta={s.meta}
        actions={
          <Button asChild variant="secondary">
            <Link to="/admin/mapping/clients">{s.mapClients}</Link>
          </Button>
        }
      />
      <StandardDashboardsNotice tenantId={tenantId} />
      {connectors.isPending && (
        <div role="status" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {ORDER.map((source) => (
            <SkeletonCard key={source} lines={3} />
          ))}
        </div>
      )}
      {connectors.isError && (
        <ErrorState
          title={s.loadFailedTitle}
          description={s.loadFailedBody}
          retryLabel={s.retry}
          onRetry={() => void connectors.refetch()}
        />
      )}
      {connectors.isSuccess && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {cards.map((connector) => (
            <ConnectedCard key={connector.source} connector={connector} tenantId={tenantId} />
          ))}
        </div>
      )}
    </>
  );
}
