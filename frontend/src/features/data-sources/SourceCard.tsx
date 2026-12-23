import { ChevronRight, Clock, LoaderCircle } from 'lucide-react';
import { Link } from '@tanstack/react-router';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { excludedStrings } from '@/features/excluded-pages/strings';
import type { Connector, ConnectorStatus } from './api';
import { SourceLogo } from './SourceLogo';
import { dataSourcesStrings as s } from './strings';
import { syncStrings as t } from './sync-strings';

const STATUS: Record<ConnectorStatus, { label: string; tone: 'neutral' | 'success' | 'error' }> = {
  not_connected: { label: s.statusNotConnected, tone: 'neutral' },
  connected: { label: s.statusConnected, tone: 'success' },
  sync_failed: { label: s.statusFailed, tone: 'error' },
};

const berlin = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
const formatTime = (iso: string) => berlin.format(new Date(iso));

interface SourceCardProps {
  connector: Connector;
  // A button shows only when the page passes its handler.
  onConnect?: (source: Connector['source']) => void;
  onManage?: (source: Connector['source']) => void;
  // The page passes these: the unlinked client records of Notion or HubSpot, and the retry of a failed import.
  reviewCount?: number;
  onRetry?: () => void;
  retryPending?: boolean;
  retryFailed?: boolean;
  // A source with access and no first import offers "Continue setup" (REQ-089).
  onContinue?: (connector: Connector) => void;
  // Notion only: opens the list of the pages that stay out (REQ-057). It shows with and without access,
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
  const { label, tone } = STATUS[status];
  const connected = status !== 'not_connected';
  const resume = status === 'connected' && firstImport.state === 'none' && onContinue;
  const handler = resume ? () => onContinue(connector) : connected ? onManage : onConnect;
  const action = resume ? t.continueSetup : connected ? s.manage : s.connect;
  const counts = s.countItems(connector.counts);
  const importLine =
    firstImport.state === 'scheduled'
      ? { icon: Clock, text: s.importScheduled(firstImport.runAfter ? formatTime(firstImport.runAfter) : null) }
      : firstImport.state === 'running'
        ? { icon: LoaderCircle, text: s.importRunning }
        : null;

  return (
    <Card className="flex flex-col">
      <CardHeader
        headingLevel={2}
        title={name}
        meta={s.sourceKind(source)}
        media={<SourceLogo source={source} />}
        headingProps={{ id: `source-${source}-heading`, tabIndex: -1 }}
        // The badge is dot and word: the word carries the status, not the colour (REQ-076).
        actions={<Badge status={tone}>{label}</Badge>}
      />
      <div className="space-y-4">
        {(status === 'sync_failed' || firstImport.state === 'failed') && (
          <div className="space-y-2 rounded-md border border-error-border bg-error-bg p-3">
            {status !== 'sync_failed' && <p className="text-label text-error-fg">{s.statusFailed}</p>}
            {/* A later run of another kind can succeed: then the failed first import names the cause (AIAD-527). */}
            <p className="text-body text-error-fg">
              {(status === 'sync_failed'
                ? connector.lastRun?.message
                : (firstImport.message ?? connector.lastRun?.message)) ?? s.importFailed}
            </p>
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
        {connected && counts.length > 0 && (
          <dl className="flex flex-wrap gap-x-8 gap-y-3">
            {counts.map((count) => (
              <div key={count.entity} className="flex flex-col-reverse">
                <dt className="text-caption text-text-muted first-letter:uppercase">{count.label}</dt>
                <dd className="text-metric-sm tabular-nums text-text-primary">{count.value}</dd>
              </div>
            ))}
          </dl>
        )}
        {connected && !counts.length && !importLine && <p className="text-body text-text-secondary">{s.noRecords}</p>}
        {!connected && <p className="text-body text-text-secondary">{s.sourceImports(source)}</p>}
        {connected && importLine && (
          <p className="flex items-center gap-1.5 text-label text-text-secondary">
            <importLine.icon aria-hidden="true" className="size-4 shrink-0" />
            {importLine.text}
          </p>
        )}
        {(!!reviewCount || onExcluded) && (
          <div className="flex flex-wrap items-center gap-2">
            {!!reviewCount && (
              <Link
                to="/admin/data-sources/$source/review-clients"
                params={{ source }}
                aria-label={s.reviewClientsFor(name, reviewCount)}
                className="inline-flex h-7 items-center gap-1 rounded-sm border border-info-border bg-info-bg pr-1.5 pl-2.5 text-label text-info-fg hover:underline"
              >
                {s.reviewClients(reviewCount)}
                <ChevronRight aria-hidden="true" className="size-4 shrink-0" />
              </Link>
            )}
            {onExcluded && (
              <Button variant="ghost" size="sm" className={reviewCount ? undefined : '-ml-2.5'} onClick={onExcluded}>
                {excludedStrings.cardAction(excludedCount)}
              </Button>
            )}
          </div>
        )}
      </div>
      <div className="mt-auto pt-4">
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-t border-border-subtle pt-4">
          {connected && (
            <p className="text-caption text-text-secondary">
              {connector.paused && <span className="font-medium text-warning-fg">{s.paused}</span>}
              {connector.paused && ' · '}
              {connector.lastSuccessAt ? s.lastSync(formatTime(connector.lastSuccessAt)) : s.notSynced}
            </p>
          )}
          {handler && (
            <Button
              // One node per action: a "Connect" button that turns into "Manage" would fade from blue to white.
              key={action}
              variant={connected && !resume ? 'secondary' : 'primary'}
              size="sm"
              className="ml-auto"
              aria-label={resume ? t.continueLabel(name) : s.cardAction(action, name)}
              onClick={() => handler(source)}
            >
              {action}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
