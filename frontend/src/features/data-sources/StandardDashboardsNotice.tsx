import { CircleAlert, CircleCheck, Info } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { usePrebuiltDashboards, useRetryPrebuiltDashboards } from './prebuilt-dashboards';

export const standardDashboardsStrings = {
  waiting: 'AIAD creates the standard dashboards after the first import.',
  created: 'The standard dashboards are ready: Management Overview, Capacity and Delivery.',
  failed: 'AIAD could not create the standard dashboards.',
  retryFailed: 'AIAD could not start a new try. Try again later.',
  retry: 'Try again',
};
const s = standardDashboardsStrings;

export function StandardDashboardsNotice({ tenantId }: { tenantId: string }) {
  const state = usePrebuiltDashboards(tenantId);
  const retry = useRetryPrebuiltDashboards(tenantId);
  if (!state.data) return null;

  switch (state.data.state) {
    case 'created':
      return <Alert className="mb-4" status="success" icon={<CircleCheck className="size-4" />} title={s.created} />;
    case 'failed':
      return (
        <Alert
          className="mb-4"
          status="error"
          icon={<CircleAlert className="size-4" />}
          title={s.failed}
          action={
            <Button size="sm" variant="secondary" disabled={retry.isPending} onClick={() => retry.mutate()}>
              {s.retry}
            </Button>
          }
        >
          {retry.isError && s.retryFailed}
        </Alert>
      );
    default:
      return <Alert className="mb-4" status="info" icon={<Info className="size-4" />} title={s.waiting} />;
  }
}
