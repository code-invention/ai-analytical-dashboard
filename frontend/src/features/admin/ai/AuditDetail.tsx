import { Bot, CheckCheck, Database, MessageSquare, Settings, Wrench, type LucideIcon } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import type { AuditEvent } from './api';
import { formatDateTime, formatTokens, formatUsd } from './format';
import { IconTile } from './IconTile';
import { auditStrings as s } from './strings';

const ICONS: Record<string, LucideIcon> = {
  question: MessageSquare,
  model_call: Bot,
  tool_call: Wrench,
  sql: Database,
  approval: CheckCheck,
  admin_change: Settings,
};

export const stepLabel = (step: string) => s.steps[step] ?? step;
// An admin change has a name in words; a tool or a model keeps its technical name.
export const toolLabel = (entry: Pick<AuditEvent, 'step' | 'tool'>) =>
  entry.tool === null ? null : entry.step === 'admin_change' ? (s.actions[entry.tool] ?? entry.tool) : entry.tool;

// Status is a word plus a dot, never colour alone.
export function StatusBadge({ status }: { status: string }) {
  const tone = status === 'ok' ? 'success' : status === 'failed' ? 'error' : 'warning';
  return <Badge status={tone}>{s.status[status] ?? status}</Badge>;
}

export function AuditDetail({ entry, canSeeContent, onClose }: { entry: AuditEvent; canSeeContent: boolean; onClose: () => void }) {
  const Icon = ICONS[entry.step] ?? Settings;
  const tool = toolLabel(entry);
  // label, value, monospace
  const rows: [string, string, boolean][] = [
    [s.columns.time, formatDateTime(entry.at), false],
    [s.columns.user, entry.userName ?? s.unknownUser, false],
    // The Share dialog of a dashboard asks for this ID.
    [s.userId, entry.userId, true],
  ];
  if (tool !== null) rows.push([s.detail[entry.step] ?? s.tool, tool, entry.step !== 'admin_change']);
  // Only a model call has tokens and a cost: the other steps do not show empty figures.
  if (entry.tokensIn + entry.tokensOut > 0 || entry.costUsd > 0)
    rows.push([s.tokensIn, formatTokens(entry.tokensIn), true], [s.tokensOut, formatTokens(entry.tokensOut), true], [s.cost, formatUsd(entry.costUsd), true]);
  if (entry.durationMs > 0) rows.push([s.duration, s.durationMs(entry.durationMs), true]);
  return (
    <Dialog
      open
      size="lg"
      title={stepLabel(entry.step)}
      icon={
        <IconTile>
          <Icon className="size-5" />
        </IconTile>
      }
      onRequestClose={onClose}
      footer={
        <Button variant="secondary" onClick={onClose}>
          {s.close}
        </Button>
      }
    >
      <dl className="grid grid-cols-[auto_1fr] items-center gap-x-6 gap-y-2">
        <div className="contents">
          <dt className="text-text-muted">{s.columns.status}</dt>
          <dd>
            <StatusBadge status={entry.status} />
          </dd>
        </div>
        {rows.map(([label, value, mono]) => (
          <div key={label} className="contents">
            <dt className="text-text-muted">{label}</dt>
            <dd className={`min-w-0 break-words text-text-primary ${mono ? 'font-mono tabular-nums' : ''}`}>{value}</dd>
          </div>
        ))}
      </dl>
      <h3 className="mt-5 text-label text-text-primary">{s.content}</h3>
      {entry.content !== null ? (
        <p className="mt-2 whitespace-pre-wrap break-words rounded-md border border-border-subtle bg-bg-subtle p-3 font-mono text-text-primary">{entry.content}</p>
      ) : (
        <p className="mt-1 text-text-muted">{canSeeContent ? s.noContent : s.noRole}</p>
      )}
    </Dialog>
  );
}
