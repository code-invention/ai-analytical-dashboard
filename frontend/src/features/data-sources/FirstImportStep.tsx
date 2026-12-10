import { useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CircleAlert } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { connectorsKey, useConnectors } from './api';
import { connectStrings as c } from './connect-strings';
import { ConfirmPanel, Footer, useGuard, useMounted, useRefocus, type StepProps } from './StepParts';
import { importWindow, startImport } from './sync';
import { syncStrings as t } from './sync-strings';
import { dataSourcesStrings as s } from './strings';

const berlin = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Berlin', ...options });
const clock = berlin({ hour: '2-digit', minute: '2-digit', hour12: false });
const dateTime = berlin({ dateStyle: 'medium', timeStyle: 'short' });

// Step 4: when the first import starts (REQ-092). "Start now" needs a confirmation.
export function FirstImportStep({ source, tenantId, guardRef, footerEl, headingRef, onClose, onNext }: StepProps) {
  const queryClient = useQueryClient();
  const connectors = useConnectors(tenantId);
  const win = useQuery({ queryKey: ['admin', 'source-lists', tenantId, 'win'], queryFn: async () => {
    const outcome = await importWindow();
    if (!outcome.ok) throw outcome;
    return outcome.data;
  }, retry: false, gcTime: 0 });
  const root = useRef<HTMLDivElement>(null);
  const mounted = useMounted();
  const running = useRef(false);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  useRefocus(confirming, root, headingRef);
  useGuard(guardRef, busy, confirming && !busy ? () => setConfirming(false) : undefined);

  const name = s.sourceName(source);
  const first = connectors.data?.find((x) => x.source === source)?.firstImport;
  const state = first?.state ?? 'none';
  const inside = win.data?.insideBusinessHours ?? false;
  const queued = state === 'scheduled' || state === 'running' || state === 'succeeded';

  const run = async (startNow: boolean) => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError(undefined);
    const outcome = await startImport(source, startNow);
    running.current = false;
    if (outcome.ok) void queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) });
    if (!mounted.current) return;
    setBusy(false);
    if (outcome.ok) onNext();
    else {
      setConfirming(false);
      setError(t.importFailed(outcome.status));
    }
  };
  // Finish with a scheduled or running import queues nothing.
  const finish = () => (queued ? onNext() : void run(false));

  let message: string | null = null;
  if (state === 'scheduled') message = t.alreadyScheduled(first?.runAfter ? dateTime.format(new Date(first.runAfter)) : null);
  else if (state === 'running') message = t.alreadyRunning;
  else if (state === 'succeeded') message = t.alreadyDone;
  else if (win.data) message = inside ? t.startsToday(clock.format(new Date(win.data.startsAt))) : t.startsNow;

  if (confirming) {
    return (
      <div ref={root}>
        <ConfirmPanel title={t.startNowTitle} confirmLabel={t.startNowConfirm} cancelLabel={t.cancel} focus="cancel" busy={busy} error={error} onConfirm={() => void run(true)} onCancel={() => setConfirming(false)}>
          {t.startNowBody(name)}
        </ConfirmPanel>
      </div>
    );
  }
  return (
    <div ref={root} className="space-y-4">
      {win.isPending && (
        <p role="status" aria-busy="true" className="text-body text-text-secondary">
          {t.loading}
        </p>
      )}
      {win.isError && (
        <div className="space-y-3">
          <p role="alert" className="text-body text-error-fg">
            {t.windowFailed((win.error as { status?: number }).status ?? 0)}
          </p>
          <Button variant="secondary" onClick={() => void win.refetch()}>
            {t.tryAgain}
          </Button>
        </div>
      )}
      {message && <p className="text-body">{message}</p>}
      {busy && (
        <p role="status" aria-busy="true" className="text-body text-text-secondary">
          {t.starting}
        </p>
      )}
      {error && (
        <Alert status="error" title={error} icon={<CircleAlert className="size-4" />} />
      )}
      <Footer el={footerEl}>
        {inside && (state === 'none' || state === 'failed') && (
          <Button key="now" variant="secondary" disabled={busy} onClick={() => setConfirming(true)}>
            {t.startNow}
          </Button>
        )}
        {win.isError && !queued ? (
          <Button key="close" onClick={onClose}>
            {c.close}
          </Button>
        ) : (
          <Button key="finish" disabled={win.isPending || busy} loading={busy} onClick={finish}>
            {t.finish}
          </Button>
        )}
      </Footer>
    </div>
  );
}
