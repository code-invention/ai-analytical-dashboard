import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';
import { Card } from './card';

type Tone = 'success' | 'warning' | 'error' | 'neutral';

const deltaClasses: Record<Tone, string> = {
  success: 'bg-success-bg text-success-fg',
  warning: 'bg-warning-bg text-warning-fg',
  error: 'bg-error-bg text-error-fg',
  neutral: 'bg-bg-muted text-text-secondary',
};

type StatCardProps = {
  label: string;
  value: string;
  // A unit after the value, for example "h" or "USD".
  unit?: string;
  delta?: string;
  tone?: Tone;
  sub?: string;
  // A tile before the label, for example an IconTile.
  icon?: ReactNode;
  // Below the value: a meter, a small chart or a list.
  children?: ReactNode;
  className?: string;
};

// Presentational: the caller formats the value. The delta is a chip with a word, so colour is not the only cue.
export function StatCard({ label, value, unit, delta, tone = 'neutral', sub, icon, children, className }: StatCardProps) {
  return (
    <Card className={cn('group relative flex flex-col gap-3 overflow-hidden', className)}>
      <div className="flex items-center gap-2.5">
        {icon}
        <p className="text-label text-text-secondary">{label}</p>
      </div>
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <p className="text-metric tabular-nums text-text-primary">
          {value}
          {unit && <span className="ml-1 text-body-lg font-medium text-text-muted">{unit}</span>}
        </p>
        {delta && (
          <span className={cn('inline-flex h-5.5 items-center rounded-full px-2 text-caption font-medium', deltaClasses[tone])}>
            {delta}
          </span>
        )}
      </div>
      {children}
      {sub && <p className="text-caption text-text-muted">{sub}</p>}
    </Card>
  );
}
