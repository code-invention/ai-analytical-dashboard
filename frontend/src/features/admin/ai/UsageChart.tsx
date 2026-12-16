import { useState } from 'react';
import { cn } from '@/lib/utils';
import { formatBucket, formatCompact, formatTick, formatTokens, formatUsd } from './format';
import { niceMax, type Bucket } from './periods';
import { usageStrings as s } from './strings';

export type Measure = 'tokens' | 'cost';

const valueOf = (b: Bucket, measure: Measure) => (measure === 'tokens' ? b.tokens : b.costUsd);
const axis = (n: number, measure: Measure) => (measure === 'tokens' ? formatCompact(n) : formatUsd(n));
const exact = (n: number, measure: Measure) => (measure === 'tokens' ? formatTokens(n) : formatUsd(n));

// A compact bar strip: the EChart widget is sized for a dashboard tile and turns the names of 30 bars.
// The picture is for the eye. The numbers table under it gives every value to keyboard and screen reader users.
export function UsageChart({ periods, measure, granularity }: { periods: Bucket[]; measure: Measure; granularity: 'day' | 'month' }) {
  const [hover, setHover] = useState<number | null>(null);
  const values = periods.map((p) => valueOf(p, measure));
  const total = values.reduce((sum, v) => sum + v, 0);
  const highest = Math.max(...values);
  const peakPeriod = periods[values.indexOf(highest)];
  // Without use there is no highest period to name.
  const label = [
    s.chartLabel(s[measure], granularity, exact(total, measure)),
    highest > 0 && peakPeriod && s.chartPeak(exact(highest, measure), formatBucket(peakPeriod.date, granularity)),
  ]
    .filter(Boolean)
    .join(' ');
  const last = periods.length - 1;
  const top = niceMax(highest);
  // One name per week for days; every month has room for its name.
  const hasTick = (i: number) => granularity === 'month' || (last - i) % 7 === 0;
  const shown = hover === null ? undefined : periods[hover];

  return (
    <div className="flex gap-3">
      <div aria-hidden="true" className="flex h-44 w-12 shrink-0 flex-col justify-between text-right font-mono text-caption text-text-muted">
        <span className="-translate-y-1/2">{axis(top, measure)}</span>
        <span>{axis(top / 2, measure)}</span>
        <span className="translate-y-1/2">{axis(0, measure)}</span>
      </div>
      <div className="min-w-0 flex-1">
        <div role="img" aria-label={label} className="relative h-44 border-b border-border-default" onMouseLeave={() => setHover(null)}>
          <div className="absolute inset-x-0 top-0 border-t border-border-subtle" />
          <div className="absolute inset-x-0 top-1/2 border-t border-border-subtle" />
          <div className="absolute inset-0 flex items-end gap-0.5">
            {periods.map((p, i) => (
              // The column takes the full height, so the pointer finds a short bar too.
              <div key={p.date} className="flex h-full min-w-0 flex-1 items-end justify-center" onMouseEnter={() => setHover(i)}>
                <div
                  data-testid="usage-bar"
                  className={cn('w-full max-w-10 rounded-t-xs bg-chart-1', values[i] ? 'min-h-0.5' : '', hover !== null && hover !== i && 'opacity-60')}
                  style={{ height: `${((values[i] ?? 0) / top) * 100}%` }}
                />
              </div>
            ))}
          </div>
          {shown && hover !== null && (
            <div
              className="pointer-events-none absolute top-1 z-10 -translate-x-1/2 whitespace-nowrap rounded-md border border-border-default bg-bg-surface px-3 py-2 text-caption shadow-md"
              // Kept inside the plot at both ends.
              style={{ left: `${Math.min(88, Math.max(12, ((hover + 0.5) / periods.length) * 100))}%` }}
            >
              <p className="font-medium text-text-primary">{formatBucket(shown.date, granularity)}</p>
              <p className="tabular-nums text-text-secondary">
                {formatTokens(shown.tokens)} {s.tokens.toLowerCase()} · {formatUsd(shown.costUsd)}
              </p>
            </div>
          )}
        </div>
        <div aria-hidden="true" className="mt-1 flex gap-0.5 font-mono text-caption text-text-muted">
          {periods.map((p, i) => (
            // The last name ends at the edge of the plot: it does not run out of the card.
            <span key={p.date} className={cn('flex min-w-0 flex-1 whitespace-nowrap', i === last ? 'justify-end' : 'justify-center')}>
              {hasTick(i) ? formatTick(p.date, granularity) : ''}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
