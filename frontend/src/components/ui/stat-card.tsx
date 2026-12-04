import { Badge } from './badge';
import { Card } from './card';

type StatCardProps = {
  label: string;
  value: string;
  delta?: string;
  tone?: 'success' | 'warning' | 'error' | 'neutral';
  sub?: string;
};

// Presentational: the caller formats the value. The delta is a badge with a word, so colour is not the only cue.
export function StatCard({ label, value, delta, tone = 'neutral', sub }: StatCardProps) {
  return (
    <Card className="flex flex-col gap-2">
      <p className="text-label text-text-secondary">{label}</p>
      <div className="flex items-baseline gap-2">
        <p className="text-heading-1 tabular-nums">{value}</p>
        {delta && <Badge status={tone}>{delta}</Badge>}
      </div>
      {sub && <p className="text-caption text-text-muted">{sub}</p>}
    </Card>
  );
}
