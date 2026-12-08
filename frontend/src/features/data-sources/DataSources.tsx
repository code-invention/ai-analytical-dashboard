import { PageHeader } from '@/components/shell/PageHeader';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { useEffect, useRef, useState } from 'react';
import { useConnectors, type Connector, type SourceId } from './api';
import { ConnectDialog } from './ConnectDialog';
import { SourceCard } from './SourceCard';
import { dataSourcesStrings as s } from './strings';
import { firstOpenStep, type StartStep } from './sync';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'hubspot'];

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
      <PageHeader title={s.title} meta={s.meta} />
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
            <SourceCard
              key={connector.source}
              connector={connector}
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
