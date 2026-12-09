import { Badge } from '@/components/ui/badge';
import { drillStrings as d } from '@/features/dashboards/strings';
import { widgetStrings as s } from '@/strings';
import { EmptyWidget } from './WidgetStates';
import type { QueryResult } from './types';

const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

// Status is a badge with a word, never colour alone (REQ-076).
export function KpiTile({
  data,
  target,
  onDrill,
}: {
  data: QueryResult;
  target?: number | null;
  onDrill?: () => void;
}) {
  const valueIndex = data.columns.length > 1 ? 1 : 0;
  const value = data.rows[0]?.[valueIndex];
  if (typeof value !== 'number') return <EmptyWidget />;
  const status =
    target == null
      ? null
      : value > target
        ? ({ word: s.aboveTarget, tone: 'success' } as const)
        : value < target
          ? ({ word: s.belowTarget, tone: 'warning' } as const)
          : ({ word: s.atTarget, tone: 'neutral' } as const);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline gap-2">
        {onDrill ? (
          <button
            type="button"
            onClick={onDrill}
            className="text-heading-1 tabular-nums underline decoration-dotted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
          >
            {format.format(value)}
            <span className="sr-only"> {d.showRecords(String(data.columns[valueIndex]))}</span>
          </button>
        ) : (
          <p className="text-heading-1 tabular-nums">{format.format(value)}</p>
        )}
        {status && <Badge status={status.tone}>{status.word}</Badge>}
      </div>
      <p className="text-caption text-text-muted">
        {data.columns[valueIndex]}
        {target != null && ` · ${s.target}: ${format.format(target)}`}
      </p>
    </div>
  );
}
