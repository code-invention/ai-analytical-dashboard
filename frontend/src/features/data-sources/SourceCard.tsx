import { CircleAlert, CircleCheck, CircleDashed, type LucideIcon } from 'lucide-react';
import { Link } from '@tanstack/react-router';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { excludedStrings } from '@/features/excluded-pages/strings';
import type { Connector, ConnectorStatus } from './api';
import { dataSourcesStrings as s } from './strings';
import { syncStrings as t } from './sync-strings';

const STATUS: Record<ConnectorStatus, { label: string; tone: 'neutral' | 'success' | 'error'; icon: LucideIcon }> = {
  not_connected: { label: s.statusNotConnected, tone: 'neutral', icon: CircleDashed },
  connected: { label: s.statusConnected, tone: 'success', icon: CircleCheck },
  sync_failed: { label: s.statusFailed, tone: 'error', icon: CircleAlert },
};

const berlin = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
const formatTime = (iso: string) => berlin.format(new Date(iso));
const berlinDay = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  timeZone: 'Europe/Berlin',
});
const berlinClock = new Intl.DateTimeFormat('en-GB', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Europe/Berlin',
});

interface SourceCardProps {
  connector: Connector;
  // A button shows only when the page passes its handler.
  onConnect?: (source: Connector['source']) => void;
  onManage?: (source: Connector['source']) => void;
  // The page passes these: the unlinked client records of TeamOS or HubSpot, and the retry of a failed import.
  reviewCount?: number;
  onRetry?: () => void;
  retryPending?: boolean;
  retryFailed?: boolean;
  // A source with access and no first import offers "Continue setup" (REQ-089).
  onContinue?: (connector: Connector) => void;
  // TeamOS only: opens the list of the pages that stay out (REQ-057). It shows with and without access,
  // because the list must be ready before the first import. The count shows when the list has loaded.
  onExcluded?: () => void;
  excludedCount?: number;
}

export function SourceCard({
  connector,
  onConnect,
  onManage,
  reviewCount,
  onRetry,
  retryPending,
  retryFailed,
  onContinue,
  onExcluded,
  excludedCount,
}: SourceCardProps) {
  const { source, status, firstImport } = connector;
  const name = s.sourceName(source);
  const { label, tone, icon: Icon } = STATUS[status];
  const connected = status !== 'not_connected';
  const resume = status === 'connected' && firstImport.state === 'none' && onContinue;
  const handler = resume ? () => onContinue(connector) : connected ? onManage : onConnect;
  const action = resume ? t.continueSetup : connected ? s.manage : s.connect;
  const counts = s.counts(connector.counts);

  return (
    <Card>
      <CardHeader
        headingLevel={2}
        title={name}
        headingProps={{ id: `source-${source}-heading`, tabIndex: -1 }}
        actions={
          handler && (
            <Button variant="secondary" size="sm" aria-label={resume ? t.continueLabel(name) : s.cardAction(action, name)} onClick={() => handler(source)}>
              {action}
            </Button>
          )
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        <Badge status={tone}>
          <Icon aria-hidden="true" className="size-3.5" />
          {label}
        </Badge>
        {connector.paused && <span className="text-caption text-text-secondary">{s.paused}</span>}
      </div>
      {(status === 'sync_failed' || firstImport.state === 'failed') && (
        <div className="mt-3 space-y-2">
          {status !== 'sync_failed' && <p className="text-label text-error-fg">{s.statusFailed}</p>}
          <p className="text-body text-error-fg">{connector.lastRun?.message ?? s.importFailed}</p>
          {firstImport.state === 'failed' && onRetry && (
            <Button variant="secondary" size="sm" loading={retryPending} onClick={onRetry}>
              {s.retry}
            </Button>
          )}
          {retryFailed && (
            <p role="alert" className="text-body text-error-fg">
              {s.retryFailed}
            </p>
          )}
        </div>
      )}
      {connected && (
        <dl className="mt-3 space-y-1 text-body text-text-secondary">
          <dt className="sr-only">Last sync</dt>
          <dd>{connector.lastSuccessAt ? s.lastSync(formatTime(connector.lastSuccessAt)) : s.notSynced}</dd>
          <dt className="sr-only">Records</dt>
          <dd>{counts || s.noRecords}</dd>
          {firstImport.state === 'scheduled' && (
            <>
              <dt className="sr-only">First import</dt>
              <dd>{s.importScheduled(firstImport.runAfter ? formatTime(firstImport.runAfter) : null)}</dd>
            </>
          )}
          {firstImport.state === 'succeeded' && firstImport.endedAt && (
            <>
              <dt className="sr-only">First import</dt>
              <dd>
                {s.importFinished(
                  berlinDay.format(new Date(firstImport.endedAt)),
                  berlinClock.format(new Date(firstImport.endedAt)),
                  s.counts(firstImport.counts ?? {}).replaceAll(' \u00b7 ', ', '),
                )}
              </dd>
            </>
          )}
          {firstImport.state === 'running' && (
            <>
              <dt className="sr-only">First import</dt>
              <dd>{s.importRunning}</dd>
            </>
          )}
        </dl>
      )}
      {!!reviewCount && (
        <Link
          to="/admin/data-sources/$source/review-clients"
          params={{ source }}
          aria-label={s.reviewClientsFor(name, reviewCount)}
          className="mt-3 inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline"
        >
          {s.reviewClients(reviewCount)}
        </Link>
      )}
      {onExcluded && (
        <div className="mt-3">
          <button type="button" onClick={onExcluded} className="inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline">
            {excludedStrings.cardAction(excludedCount)}
          </button>
        </div>
      )}
    </Card>
  );
}
