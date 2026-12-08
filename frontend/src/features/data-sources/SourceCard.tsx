import { CircleAlert, CircleCheck, CircleDashed, type LucideIcon } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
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

interface SourceCardProps {
  connector: Connector;
  // A button shows only when the page passes its handler.
  onConnect?: (source: Connector['source']) => void;
  onManage?: (source: Connector['source']) => void;
  // A source with access and no first import offers "Continue setup" (REQ-089).
  onContinue?: (connector: Connector) => void;
}

export function SourceCard({ connector, onConnect, onManage, onContinue }: SourceCardProps) {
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
      {status === 'sync_failed' && connector.lastRun?.message && (
        <p className="mt-3 text-body text-error-fg">{connector.lastRun.message}</p>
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
          {firstImport.state === 'running' && (
            <>
              <dt className="sr-only">First import</dt>
              <dd>{s.importRunning}</dd>
            </>
          )}
        </dl>
      )}
    </Card>
  );
}
