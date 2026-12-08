import { Link } from '@tanstack/react-router';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { useEffect, useRef, useState } from 'react';
import { isReviewSource, useClientReview, useConnectors, useRetryImport, type Connector, type SourceId } from './api';
import { ConnectDialog } from './ConnectDialog';
import { SourceCard } from './SourceCard';
import { dataSourcesStrings as s } from './strings';
import { firstOpenStep, type StartStep } from './sync';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'hubspot'];

function ConnectedCard({
  connector,
  tenantId,
  onConnect,
  onContinue,
}: {
  connector: Connector;
  tenantId: string;
  onConnect: (source: SourceId) => void;
  onContinue: (connector: Connector) => void;
}) {
  const { source } = connector;
  const reviewable = isReviewSource(source) && connector.status !== 'not_connected';
  const review = useClientReview(tenantId, isReviewSource(source) ? source : 'teamos', reviewable);
  const retry = useRetryImport(tenantId);
  return (
    <SourceCard
      connector={connector}
      onConnect={onConnect}
      onContinue={onContinue}
      reviewCount={reviewable ? review.data?.length : undefined}
      onRetry={() => retry.mutate(source)}
      retryPending={retry.isPending}
      retryFailed={retry.isError}
    />
  );
}

export function DataSources({ tenantId }: { tenantId: string }) {
  const connectors = useConnectors(tenantId);
  const [connecting, setConnecting] = useState<SourceId | null>(null);
  const [startAt, setStartAt] = useState<StartStep>();
  const [filters, setFilters] = useState<Connector['filters']>();
  const restore = useRef<SourceId | null>(null);
  const cards = ORDER.flatMap((source) => connectors.data?.find((c) => c.source === source) ?? []);

  // After a pass the card turns "Connected" and its button goes away, so the opener is gone.
  // The focus then goes to the card heading, which stays.
  useEffect(() => {
    if (!restore.current || connecting) return;
    document.getElementById(`source-${restore.current}-heading`)?.focus();
    restore.current = null;
  }, [connecting]);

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
            <ConnectedCard
              key={connector.source}
              connector={connector}
              tenantId={tenantId}
              onConnect={(source) => {
                setStartAt(undefined);
                setConnecting(source);
              }}
              onContinue={(c) => {
                setStartAt(firstOpenStep(c));
                setFilters(c.filters);
                setConnecting(c.source);
              }}
            />
          ))}
        </div>
      )}
      {connecting && (
        <ConnectDialog
          source={connecting}
          tenantId={tenantId}
          startAt={startAt}
          filters={filters}
          onClose={(passed) => {
            if (passed) restore.current = connecting;
            setConnecting(null);
          }}
        />
      )}
    </>
  );
}
