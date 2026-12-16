import { ArrowUpRight } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Meter } from '@/components/ui/meter';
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
  context,
}: {
  data: QueryResult;
  // The widget title: a column with the same name does not show again under the value.
  title?: string;
  target?: number | null;
  compareTo?: string | null;
  onDrill?: () => void;
  // What the figure covers, for example "All time" or a date range.
  context?: string;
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
    context,
    compareText,
    label.toLowerCase() === title?.trim().toLowerCase() ? null : label,
    target != null ? `${s.target}: ${format.format(target)}` : null,
  ].filter(Boolean);
  // The figure leads the tile. Proportional digits: tabular digits look loose at this size.
  const figure = 'text-metric-lg text-text-primary';
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-x-3 gap-y-2">
        {onDrill ? (
          <button
            type="button"
            onClick={onDrill}
            className={`group/figure -mx-1 inline-flex items-start gap-1 rounded-md px-1 text-left hover:text-text-link focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary ${figure}`}
          >
            {format.format(value)}
            <span className="sr-only"> {d.showRecords(label)}</span>
            <ArrowUpRight
              aria-hidden="true"
              className="mt-1.5 size-4 text-text-disabled group-hover/figure:text-text-link"
              strokeWidth={2}
            />
          </button>
        ) : (
          <p className={figure}>{format.format(value)}</p>
        )}
        {change && (
          <span className="mb-2 inline-flex h-6 items-center rounded-full bg-bg-muted px-2 font-mono text-caption font-semibold text-text-secondary">
            <span aria-hidden="true">{change.arrow} </span>
            {change.text}
          </span>
        )}
        {status && (
          <Badge status={status.tone} className="mb-2">
            {status.word}
          </Badge>
        )}
      </div>
      {/* Decoration: the badge and the caption say the same in words. */}
      {target != null && target > 0 && status && (
        <Meter value={value / target} tone={status.tone === 'neutral' ? 'brand' : status.tone} className="max-w-xs" />
      )}
      {caption.length > 0 && <p className="text-caption text-text-muted">{caption.join(' · ')}</p>}
    </div>
  );
}
