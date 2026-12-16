import { Badge } from '@/components/ui/badge';
import { drillStrings as d } from '@/features/dashboards/strings';
import { columnLabel, widgetStrings as s } from '@/strings';
import { EmptyWidget } from './WidgetStates';
import type { Cell, QueryResult } from './types';

const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

const signed = new Intl.NumberFormat('en-US', {
  maximumFractionDigits: 2,
  signDisplay: 'exceptZero',
});
const percent = new Intl.NumberFormat('en-US', {
  maximumFractionDigits: 1,
  signDisplay: 'exceptZero',
});

// Change against the comparison period (REQ-034). The arrow is decoration: the text carries the meaning.
// No metric has a known "good" direction, so the style stays neutral. A zero base, or a change that
// rounds to 0%, shows the absolute change instead of a percentage.
function changeOf(value: number, previous: Cell | undefined) {
  if (typeof previous !== 'number') return null;
  const delta = value - previous;
  const absolute = signed.format(delta);
  const none = { arrow: '→', text: s.noChange };
  if (delta === 0) return none;
  const percentText = previous === 0 ? null : percent.format((delta / Math.abs(previous)) * 100);
  const text = percentText && Number.parseFloat(percentText) !== 0 ? `${percentText}%` : absolute;
  if (Number.parseFloat(text) === 0) return none;
  return { arrow: delta > 0 ? '↑' : '↓', text };
}

// Status is a badge with a word, never colour alone (REQ-076).
export function KpiTile({
  data,
  title,
  target,
  compareTo,
  onDrill,
}: {
  data: QueryResult;
  // The widget title: a column with the same name does not show again under the value.
  title?: string;
  target?: number | null;
  compareTo?: string | null;
  onDrill?: () => void;
}) {
  const valueIndex = data.columns.length > 1 ? 1 : 0;
  const value = data.rows[0]?.[valueIndex];
  if (typeof value !== 'number') return <EmptyWidget />;
  const status =
    target == null
      ? null
      : value > target
        ? ({
            word: s.gapAbove(format.format(value - target)),
            tone: 'success',
          } as const)
        : value < target
          ? ({
              word: s.gapBelow(format.format(target - value)),
              tone: 'warning',
            } as const)
          : ({ word: s.atTarget, tone: 'neutral' } as const);
  const change = compareTo ? changeOf(value, data.compareRows?.[0]?.[valueIndex]) : null;
  const period = compareTo ? (s.comparePeriods[compareTo] ?? compareTo) : '';
  const label = columnLabel(data.columns[valueIndex]);
  const compareText = !compareTo
    ? null
    : change
      ? s.vsPeriod(period)
      : data.compareNotSupported
        ? s.compareNotSupported
        : data.compareNeedsRange
          ? s.compareNeedsRange
          : s.noComparison;
  const caption = [
    compareText,
    label.toLowerCase() === title?.trim().toLowerCase() ? null : label,
    target != null ? `${s.target}: ${format.format(target)}` : null,
  ].filter(Boolean);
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
            <span className="sr-only"> {d.showRecords(label)}</span>
          </button>
        ) : (
          <p className="text-heading-1 tabular-nums">{format.format(value)}</p>
        )}
        {change && (
          <span className="font-mono text-caption text-text-secondary">
            <span aria-hidden="true">{change.arrow} </span>
            {change.text}
          </span>
        )}
        {status && <Badge status={status.tone}>{status.word}</Badge>}
      </div>
      {caption.length > 0 && <p className="text-caption text-text-muted">{caption.join(' · ')}</p>}
    </div>
  );
}
