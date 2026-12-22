import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { CircleAlert, CircleCheck, KeyRound, Pause, Play, PlugZap, SlidersHorizontal } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';
import { connectorsKey, type Connector } from './api';
import { confirmCleanup, pause, removeAccess, resume, testAccess, useRuns, useStopped } from './manage';
import { SourceLogo } from './SourceLogo';
import { hasSyncChoice, type Outcome } from './sync';
import { manageStrings as m } from './manage-strings';
import { ConfirmPanel } from './StepParts';
import { dataSourcesStrings as s } from './strings';
import { syncStrings } from './sync-strings';

const loading = syncStrings.loading;
// Table header cell: the Artifact table pattern (mono overline token, muted text).
const TH = 'h-9.5 px-3 text-left font-mono text-overline uppercase text-text-muted';

const berlin = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
const time = (iso: string) => berlin.format(new Date(iso));
// The runs are recent: a short form without the year keeps each start time on one line.
const berlinShort = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin' });
const RUN_TONE = { running: 'info', success: 'success', failed: 'error' } as const;

interface ManagePanelProps {
  connector: Connector;
  tenantId: string;
  onClose: () => void;
  // After "Remove access": the warning of the server, when the provider can still list the AIAD connection.
  onRemoved?: (warning?: string) => void;
  onReplace: () => void;
  onChangeSync: () => void;
}

export function ManagePanel({ connector, tenantId, onClose, onRemoved, onReplace, onChangeSync }: ManagePanelProps) {
  const { source, status, paused, firstImport } = connector;
  const name = s.sourceName(source);
  const queryClient = useQueryClient();
  const runs = useRuns(tenantId, source);
  const stopped = useStopped(tenantId, source);
  const [busy, setBusy] = useState(false);
  const [testing, setTesting] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string }>();
  // The confirmation that shows in place of the panel body.
  const [confirm, setConfirm] = useState<'remove' | 'cleanup' | null>(null);
  const removeButton = useRef<HTMLButtonElement>(null);
  const cleanupButton = useRef<HTMLButtonElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  // Where the focus goes when a confirmation closes: the button that opened it, or the heading when that button is gone or the call failed (REQ-076).
  const back = useRef<'button' | 'heading'>('button');
  const was = useRef<typeof confirm>(null);
  useEffect(() => {
    if (was.current && !confirm) {
      const opener = was.current === 'remove' ? removeButton.current : cleanupButton.current;
      (back.current === 'button' && opener && !opener.disabled ? opener : heading.current)?.focus();
    }
    was.current = confirm;
  }, [confirm]);
  // The stopped run stays visible until the worker starts a new reconcile: one confirmation per run.
  const [confirmedRun, setConfirmedRun] = useState<string>();

  // One action at a time; the card and the lists refresh after each call.
  const act = async (run: () => Promise<Outcome<unknown>>, done: (data: never) => { ok: boolean; text: string } | undefined, failed: (status: number) => string) => {
    setBusy(true);
    setMessage(undefined);
    const outcome = await run();
    void queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) });
    void queryClient.invalidateQueries({ queryKey: ['admin', 'reconcile-stopped', tenantId, source] });
    void queryClient.invalidateQueries({ queryKey: ['admin', 'sync-runs', tenantId, source] });
    setBusy(false);
    setMessage(outcome.ok ? done(outcome.data as never) : { ok: false, text: failed(outcome.status) });
    return outcome.ok;
  };

  const test = async () => {
    setTesting(true);
    try {
      return await act(
        () => testAccess(source),
        (r: { ok: boolean; message: string }) => ({ ok: r.ok, text: r.ok ? m.testPassed : m.testFailed(r.message) }),
        m.actionFailed,
      );
    } finally {
      setTesting(false);
    }
  };
  // A confirm step shows only its own errors: clear the old message when it opens.
  const openConfirm = (step: 'remove' | 'cleanup') => {
    setMessage(undefined);
    setConfirm(step);
  };
  const remove = async () => {
    let warning: string | undefined;
    const keep = (data: { warning?: string }) => {
      warning = data.warning;
      return undefined;
    };
    if (await act(() => removeAccess(source), keep, m.actionFailed)) {
      onRemoved?.(warning);
      onClose();
    } else {
      back.current = 'heading';
      setConfirm(null);
    }
  };
  const cleanup = async (runId: string) => {
    const ok = await act(() => confirmCleanup(source, runId), () => ({ ok: true, text: m.cleanupQueued }), m.cleanupFailed);
    if (ok) setConfirmedRun(runId);
    back.current = 'heading';
    setConfirm(null);
  };
  // The cleanup step needs the stopped run: when a refetch removes it, show the main view and its Close button again.
  const hasStopped = !!stopped.data;
  // The opener is gone then, so the focus goes to the heading.
  if (confirm === 'cleanup' && !hasStopped) {
    setConfirm(null);
  }
  const cancel = () => {
    back.current = 'button';
    setConfirm(null);
  };
  const cleanupList = (
    <ul className="my-2 list-disc pl-5">
      {Object.entries(stopped.data?.entities ?? {})
        .filter(([, e]) => e.toDelete > 0)
        .map(([entity, e]) => (
          <li key={entity}>{s.counts({ [entity]: e.toDelete })}</li>
        ))}
    </ul>
  );

  // A Connected source can have a failed run in the list: show its message, so the line agrees with the table.
  const failedRun = runs.data?.find((r) => r.status === 'failed');
  const lastError = status === 'sync_failed' ? (connector.lastRun?.message ?? s.importFailed) : failedRun ? (failedRun.message ?? m.runFailedNoText) : null;
  const footer = confirm === 'remove' || (confirm === 'cleanup' && hasStopped) ? undefined : (
    <>
      <Button key="remove" ref={removeButton} variant="danger-outline" className="mr-auto" disabled={busy} onClick={() => openConfirm('remove')}>
        {m.remove}
      </Button>
      <Button key="close" variant="secondary" disabled={busy} onClick={onClose}>
        {m.close}
      </Button>
    </>
  );

  return (
    <Dialog open size="lg" icon={<SourceLogo source={source} />} title={m.title(source)} onRequestClose={(reason) => {
        if (busy) return;
        // Escape in a confirm step goes back to the main view; the X button and Escape in the main view close the dialog.
        if (confirm && reason === 'escape') cancel();
        else onClose();
      }} headingRef={heading} footer={footer}>
      {confirm === 'remove' ? (
        <ConfirmPanel
          title={m.removeTitle}
          confirmLabel={m.removeConfirm}
          cancelLabel={m.removeCancel}
          focus="cancel"
          destructive
          busy={busy}
          error={message && !message.ok ? message.text : undefined}
          onConfirm={() => void remove()}
          onCancel={cancel}
        >
          {m.removeBody}
        </ConfirmPanel>
      ) : confirm === 'cleanup' && stopped.data ? (
        <ConfirmPanel
          title={m.cleanupConfirmTitle}
          confirmLabel={m.cleanupRemove}
          cancelLabel={m.cleanupKeep}
          focus="cancel"
          destructive
          busy={busy}
          onConfirm={() => void cleanup(stopped.data!.runId)}
          onCancel={cancel}
        >
          {m.cleanupConfirmBody}
          {cleanupList}
        </ConfirmPanel>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge status={status === 'sync_failed' ? 'error' : 'success'}>{status === 'sync_failed' ? s.statusFailed : s.statusConnected}</Badge>
            {paused && <Badge status="warning">{s.paused}</Badge>}
          </div>
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-body">
            <dt className="text-text-secondary">{m.lastSuccess}</dt>
            <dd>{connector.lastSuccessAt ? time(connector.lastSuccessAt) : s.notSynced}</dd>
            {firstImport.state === 'succeeded' && firstImport.endedAt && (
              <>
                <dt className="text-text-secondary">{m.firstImport}</dt>
                <dd>
                  {time(firstImport.endedAt)}
                  <span className="block text-caption text-text-secondary">{s.counts(firstImport.counts ?? {})}</span>
                </dd>
              </>
            )}
          </dl>
          {lastError && (
            <section aria-labelledby="manage-error" className="rounded-lg border border-error-border bg-error-bg p-3">
              <h3 id="manage-error" className="text-label text-error-fg">
                {m.lastError}
              </h3>
              <p className="mt-1 text-body text-error-fg">{lastError}</p>
            </section>
          )}
          {stopped.isError && (
            <p role="alert" className="text-body text-error-fg">
              {m.stoppedFailed}
            </p>
          )}
          {stopped.data && (
            <Alert status="warning" title={m.cleanupTitle} icon={<CircleAlert className="size-4" />}>
              <p>{m.cleanupBody}</p>
              {cleanupList}
              {paused && <p className="mb-2">{m.cleanupPaused}</p>}
              <Button ref={cleanupButton} size="sm" disabled={paused || confirmedRun === stopped.data.runId} onClick={() => openConfirm('cleanup')}>
                {m.cleanupConfirm}
              </Button>
            </Alert>
          )}
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" disabled={busy} onClick={() => void test()}>
              <PlugZap aria-hidden="true" className="size-4" />
              {m.testAgain}
            </Button>
            <Button variant="secondary" size="sm" disabled={busy} onClick={onReplace}>
              <KeyRound aria-hidden="true" className="size-4" />
              {m.replace}
            </Button>
            {/* MOCO and HubSpot have nothing to choose: the action would open an empty step. */}
            {hasSyncChoice(source) && (
              <Button variant="secondary" size="sm" disabled={busy} onClick={onChangeSync}>
                <SlidersHorizontal aria-hidden="true" className="size-4" />
                {m.changeSync}
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              disabled={busy}
              onClick={() => void act(() => (paused ? resume(source) : pause(source)), () => undefined, m.actionFailed)}
            >
              {paused ? <Play aria-hidden="true" className="size-4" /> : <Pause aria-hidden="true" className="size-4" />}
              {paused ? m.resume : m.pause}
            </Button>
          </div>
          {testing && (
            <p role="status" className="text-body text-text-secondary">
              {m.testing}
            </p>
          )}
          {message && (
            <Alert
              status={message.ok ? 'success' : 'error'}
              title={message.text}
              icon={message.ok ? <CircleCheck className="size-4" /> : <CircleAlert className="size-4" />}
            />
          )}
          <section aria-labelledby="manage-runs" className="space-y-2">
            <h3 id="manage-runs" className="text-label text-text-primary">
              {m.runsHeading}
            </h3>
            {runs.isPending && (
              <p role="status" className="text-body text-text-secondary">
                {loading}
              </p>
            )}
            {runs.isError && (
              <p role="alert" className="text-body text-error-fg">
                {m.runsFailed}
              </p>
            )}
            {runs.isSuccess && !runs.data.length && <p className="text-body text-text-secondary">{m.noRuns}</p>}
            {!!runs.data?.length && (
              <div className="overflow-hidden rounded-lg border border-border-default">
                <table className="w-full text-left text-body">
                  <caption className="sr-only">{m.runsCaption(name)}</caption>
                  <thead>
                    <tr className="bg-bg-subtle">
                      <th scope="col" className={TH}>{m.colKind}</th>
                      <th scope="col" className={TH}>{m.colStatus}</th>
                      <th scope="col" className={TH}>{m.colStarted}</th>
                      <th scope="col" className={cn(TH, 'text-right')}>{m.colWritten}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.data.map((r) => (
                      <tr key={r.id} className="border-t border-border-subtle">
                        <td className="h-11 px-3">{m.kind(r.kind)}</td>
                        <td className="h-11 px-3">
                          <Badge status={RUN_TONE[r.status]}>{m.runStatus[r.status]}</Badge>
                        </td>
                        <td className="h-11 px-3 whitespace-nowrap text-text-secondary">{berlinShort.format(new Date(r.startedAt))}</td>
                        <td className="h-11 px-3 text-right tabular-nums">{r.recordsWritten.toLocaleString('en-US')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </Dialog>
  );
}
