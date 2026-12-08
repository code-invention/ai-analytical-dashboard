import { PageHeader } from '@/components/shell/PageHeader';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { useState } from 'react';
import { useConnectors, type SourceId } from './api';
import { ConnectDialog } from './ConnectDialog';
import { SourceCard } from './SourceCard';
import { dataSourcesStrings as s } from './strings';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'hubspot'];

export function DataSources({ tenantId }: { tenantId: string }) {
  const connectors = useConnectors(tenantId);
  const [connecting, setConnecting] = useState<SourceId | null>(null);
  const cards = ORDER.flatMap((source) => connectors.data?.find((c) => c.source === source) ?? []);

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
            <SourceCard key={connector.source} connector={connector} onConnect={setConnecting} />
          ))}
        </div>
      )}
      {connecting && <ConnectDialog source={connecting} tenantId={tenantId} onClose={() => setConnecting(null)} />}
    </>
  );
}
