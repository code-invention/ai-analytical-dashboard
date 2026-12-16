import { useId, useState } from 'react';
import { BarChart3, ChevronDown, OctagonAlert, TriangleAlert } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { SegmentedControl } from '@/components/ui/segmented-control';
import { cn } from '@/lib/utils';
import type { Usage } from './api';
import { formatBucket, formatShare, formatTokens, formatUsd } from './format';
import { fillPeriods } from './periods';
import { usageStrings as s } from './strings';
import { UsageChart, type Measure } from './UsageChart';

const th = 'h-9.5 px-4 font-mono text-overline uppercase text-text-muted';

// The state is a word next to the figure and a colour on the bar: colour never carries it alone.
function Meter({ label, value, share, cap }: { label: string; value: string; share: number | null; cap: string | null }) {
  const reached = share !== null && share >= 1;
  const near = share !== null && share >= 0.8 && !reached;
  return (
    <Card compact className="flex flex-col gap-2">
      <div className="flex min-h-5.5 items-center justify-between gap-2">
        <p className="font-mono text-overline uppercase text-text-muted">{label}</p>
        {reached && <Badge status="error">{s.capReached}</Badge>}
        {near && <Badge status="warning">{s.nearCap}</Badge>}
      </div>
      <p className="text-metric text-text-primary">{value}</p>
      {share === null || cap === null ? (
        <p className="text-caption text-text-muted">{s.noCap}</p>
      ) : (
        <>
          <div
            role="progressbar"
            aria-label={label}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.min(100, Math.round(share * 100))}
            className="h-1.5 overflow-hidden rounded-full bg-chart-track"
          >
            <div className={cn('h-full rounded-full', reached ? 'bg-error' : near ? 'bg-warning' : 'bg-action-primary')} style={{ width: `${Math.min(100, share * 100)}%` }} />
          </div>
          <p className="text-caption text-text-muted">{s.shareOfCap(formatShare(share), cap)}</p>
        </>
      )}
    </Card>
  );
}

function Numbers({ id, usage }: { id: string; usage: Usage }) {
  return (
    <div id={id} className="mt-4 overflow-x-auto rounded-lg border border-border-default bg-bg-surface">
      <table className="w-full text-left text-body">
        <caption className="sr-only">{s.tableCaption(usage.granularity)}</caption>
        <thead>
          <tr className="bg-bg-subtle">
            <th scope="col" className={th}>
              {s.period[usage.granularity]}
            </th>
            <th scope="col" className={cn(th, 'text-right')}>
              {s.tokens}
            </th>
            <th scope="col" className={cn(th, 'text-right')}>
              {s.cost}
            </th>
          </tr>
        </thead>
        <tbody>
          {usage.buckets.map((b) => (
            <tr key={b.date} className="border-t border-border-default">
              <th scope="row" className="px-4 py-3 text-left font-normal text-text-primary">
                {formatBucket(b.date, usage.granularity)}
              </th>
              <td className="px-4 py-3 text-right font-mono tabular-nums text-text-primary">{formatTokens(b.tokens)}</td>
              <td className="px-4 py-3 text-right font-mono tabular-nums text-text-primary">{formatUsd(b.costUsd)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface Props {
  usage: Usage;
  granularity: 'day' | 'month';
  onGranularity: (g: 'day' | 'month') => void;
}

export function UsageSection({ usage, granularity, onGranularity }: Props) {
  const [measure, setMeasure] = useState<Measure>('tokens');
  const [numbers, setNumbers] = useState(false);
  const numbersId = useId();
  const month = usage.monthToDate;
  const top = Math.max(month.shareOfTokenCap ?? 0, month.shareOfCostCap ?? 0);

  return (
    <div className="mb-6">
      {top >= 1 ? (
        <Alert className="mb-4" status="error" icon={<OctagonAlert className="size-5" />} title={s.reachedTitle}>
          {s.reachedBody}
        </Alert>
      ) : (
        top >= 0.8 && (
          <Alert className="mb-4" status="warning" icon={<TriangleAlert className="size-5" />} title={s.warningTitle}>
            {s.warningBody}
          </Alert>
        )
      )}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-1">
          <Meter
            label={s.tokensThisMonth}
            value={formatTokens(month.tokens)}
            share={month.shareOfTokenCap}
            cap={month.monthlyTokenCap === null ? null : formatTokens(month.monthlyTokenCap)}
          />
          <Meter
            label={s.costThisMonth}
            value={formatUsd(month.costUsd)}
            share={month.shareOfCostCap}
            cap={month.monthlyCostCapUsd === null ? null : formatUsd(month.monthlyCostCapUsd)}
          />
        </div>
        <Card>
          <CardHeader
            className="flex-wrap"
            headingLevel={2}
            title={s.chartTitle}
            meta={s.chartMeta[usage.granularity]}
            actions={
              <>
                <SegmentedControl
                  aria-label={s.measure}
                  value={measure}
                  onChange={(v) => setMeasure(v as Measure)}
                  options={[
                    { value: 'tokens', label: s.tokens },
                    { value: 'cost', label: s.cost },
                  ]}
                />
                <SegmentedControl
                  aria-label={s.granularity}
                  value={granularity}
                  onChange={(v) => onGranularity(v as 'day' | 'month')}
                  options={[
                    { value: 'day', label: s.day },
                    { value: 'month', label: s.month },
                  ]}
                />
              </>
            }
          />
          {usage.buckets.length === 0 ? (
            <EmptyState compact icon={<BarChart3 className="size-5" />} title={s.emptyTitle} description={s.emptyBody} />
          ) : (
            <>
              <UsageChart periods={fillPeriods(usage.buckets, usage.granularity)} measure={measure} granularity={usage.granularity} />
              <Button variant="ghost" size="sm" className="mt-3" aria-expanded={numbers} aria-controls={numbers ? numbersId : undefined} onClick={() => setNumbers(!numbers)}>
                <ChevronDown aria-hidden="true" className={cn('size-4 transition-transform', numbers && 'rotate-180')} />
                {numbers ? s.hideNumbers : s.showNumbers}
              </Button>
            </>
          )}
        </Card>
      </div>
      {/* Under the row, not in the card: the cards of the row keep one height. */}
      {numbers && usage.buckets.length > 0 && <Numbers id={numbersId} usage={usage} />}
    </div>
  );
}
