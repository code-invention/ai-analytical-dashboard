import { useState } from 'react';
import { Gauge } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { useUsage } from './api';
import { AuditSection } from './AuditSection';
import { CapsDialog } from './CapsDialog';
import { aiStrings, usageStrings } from './strings';
import { UsageSection } from './UsageSection';

// The usage, the caps and the audit log were three pages until 2026-12-16 (Tech Lead, page review).
export function AiAdmin({ tenantId, canSeeContent }: { tenantId: string; canSeeContent: boolean }) {
  const [granularity, setGranularity] = useState<'day' | 'month'>('day');
  const [capsOpen, setCapsOpen] = useState(false);
  const usage = useUsage(tenantId, granularity);
  const month = usage.data?.monthToDate;

  return (
    <>
      <PageHeader
        title={aiStrings.title}
        meta={aiStrings.meta}
        actions={
          // The usage answer holds the saved caps: without it the dialog has nothing to start from.
          month && (
            <Button variant="secondary" onClick={() => setCapsOpen(true)}>
              <Gauge aria-hidden="true" className="size-4" />
              {aiStrings.editCaps}
            </Button>
          )
        }
      />
      {usage.isPending && (
        <div role="status" className="mb-6">
          <SkeletonCard lines={4} />
        </div>
      )}
      {usage.isError && !usage.data && (
        <div className="mb-6">
          <ErrorState
            title={usageStrings.loadFailedTitle}
            description={usageStrings.loadFailedBody}
            retryLabel={usageStrings.retry}
            onRetry={() => void usage.refetch()}
          />
        </div>
      )}
      {usage.data && <UsageSection usage={usage.data} granularity={granularity} onGranularity={setGranularity} />}
      <AuditSection tenantId={tenantId} canSeeContent={canSeeContent} />
      {capsOpen && month && <CapsDialog tenantId={tenantId} caps={month} onClose={() => setCapsOpen(false)} />}
    </>
  );
}
