import { useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { CircleAlert, CircleCheck, Info } from 'lucide-react';
import { ApiError } from '@/api/client';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { prebuiltKey, usePrebuiltDashboards, useRetryPrebuiltDashboards } from './prebuilt-dashboards';
import { dataSourcesStrings } from './strings';

const s = dataSourcesStrings.standardDashboards;

export function StandardDashboardsNotice({ tenantId, importDone }: { tenantId: string; importDone: boolean }) {
  const state = usePrebuiltDashboards(tenantId);
  // The cache can hold the state of an earlier visit: the notice starts from the state that this visit fetched.
  if (!state.data || !state.isFetchedAfterMount) return null;
  return <Notice tenantId={tenantId} importDone={importDone} current={state.data.state} />;
}

function Notice({ tenantId, importDone, current }: { tenantId: string; importDone: boolean; current: string }) {
  const retry = useRetryPrebuiltDashboards(tenantId);
  const client = useQueryClient();
  // The button disappears when the state changes: focus moves to this container so keyboard users keep their place.
  const container = useRef<HTMLDivElement>(null);
  // A dashboard that was ready when the page opened needs no notice: the page says so only when it becomes ready.
  const [first] = useState(current);
  if (current === 'created' && first === 'created') return null;

  // An unknown state falls through to the waiting text without polling. This is fine: the OpenAPI enum and the backend Literal agree.
  // In the state none with a finished import, the Admin can start the creation.
  const canCreate = current === 'none' && importDone;
  const liveText = current === 'failed' ? '' : current === 'created' ? s.created : canCreate ? s.missing : s.waiting;
  // A 409 means a job was already open, not that this retry failed.
  const retryFailed = retry.isError && !(retry.error instanceof ApiError && retry.error.status === 409);

  const onRetry = () => {
    if (retry.isPending) return;
    retry.mutate(undefined, {
      onSuccess: () => container.current?.focus(),
      // The state is refetched by now: the button is gone unless the state is still failed.
      onError: () => {
        const now = client.getQueryData<{ state: string }>(prebuiltKey(tenantId))?.state;
        if (now !== 'failed' && !(now === 'none' && importDone)) container.current?.focus();
      },
    });
  };

  const notice =
    current === 'created' ? (
      <Alert role="group" aria-hidden="true" status="success" icon={<CircleCheck className="size-4" />} title={s.created} />
    ) : current === 'failed' ? (
      <Alert
        status="error"
        icon={<CircleAlert className="size-4" />}
        title={s.failed}
        action={
          <Button size="sm" variant="secondary" aria-disabled={retry.isPending} onClick={onRetry}>
            {s.retry}
          </Button>
        }
      >
        {retryFailed && s.retryFailed}
      </Alert>
    ) : canCreate ? (
      <Alert
        role="group"
        status="info"
        icon={<Info className="size-4" />}
        title={s.missing}
        action={
          <Button size="sm" variant="secondary" aria-disabled={retry.isPending} onClick={onRetry}>
            {s.createNow}
          </Button>
        }
      >
        {retryFailed && <span role="alert">{s.retryFailed}</span>}
      </Alert>
    ) : (
      <Alert role="group" aria-hidden="true" status="info" icon={<Info className="size-4" />} title={s.waiting} />
    );

  return (
    <div ref={container} tabIndex={-1} className="mb-4">
      {/* One live region that stays mounted: a change of its text is announced. The visible success and waiting Alerts are hidden from the accessibility tree so the sentence is there once. The failed Alert has its own alert role; the Create now Alert holds a button and stays exposed. */}
      <div role="status" data-testid="standard-dashboards-live" className="sr-only">
        {liveText}
      </div>
      {notice}
    </div>
  );
}
