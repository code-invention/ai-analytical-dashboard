import { useRef } from 'react';
import { CircleAlert, CircleCheck, Info } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { usePrebuiltDashboards, useRetryPrebuiltDashboards } from './prebuilt-dashboards';
import { dataSourcesStrings } from './strings';

const s = dataSourcesStrings.standardDashboards;

export function StandardDashboardsNotice({ tenantId }: { tenantId: string }) {
  const state = usePrebuiltDashboards(tenantId);
  const retry = useRetryPrebuiltDashboards(tenantId);
  // The button disappears after a retry: focus moves to this container so keyboard users keep their place.
  const container = useRef<HTMLDivElement>(null);
  if (!state.data) return null;

  // The key gives each state a new live region, so a screen reader announces the new text.
  const notice = (() => {
    switch (state.data.state) {
      case 'created':
        return <Alert key="created" status="success" icon={<CircleCheck className="size-4" />} title={s.created} />;
      case 'failed':
        return (
          <Alert
            key="failed"
            status="error"
            icon={<CircleAlert className="size-4" />}
            title={s.failed}
            action={
              <Button
                size="sm"
                variant="secondary"
                aria-disabled={retry.isPending}
                onClick={() => {
                  if (!retry.isPending) retry.mutate(undefined, { onSettled: () => container.current?.focus() });
                }}
              >
                {s.retry}
              </Button>
            }
          >
            {retry.isError && s.retryFailed}
          </Alert>
        );
      default:
        return <Alert key="waiting" status="info" icon={<Info className="size-4" />} title={s.waiting} />;
    }
  })();

  return (
    <div ref={container} tabIndex={-1} className="mb-4">
      {notice}
    </div>
  );
}
