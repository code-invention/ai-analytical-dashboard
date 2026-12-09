import { useState } from 'react';
import { Link } from '@tanstack/react-router';
import { BarChart3, TriangleAlert, OctagonAlert } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SegmentedControl } from '@/components/ui/segmented-control';
import { SkeletonText } from '@/components/ui/skeleton';
import { useUsage, type Usage } from './api';
import { formatBucket, formatShare, formatTokens, formatUsd } from './format';
import { usageStrings as s } from './strings';

const th = 'px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary';

function Meter({ label, value, share, cap }: { label: string; value: string; share: number | null; cap: string | null }) {
  return (
    <div className="rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
      <p className="text-label text-text-muted">{label}</p>
      <p className="mt-1 font-mono text-heading-2 text-text-primary">{value}</p>
      <p className="mt-1 text-body text-text-secondary">{share === null || cap === null ? s.noCap : s.shareOfCap(formatShare(share), cap)}</p>
      {share !== null && (
        <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.min(100, Math.round(share * 100))} className="mt-2 h-2 overflow-hidden rounded-full bg-bg-muted">
          <div className={`h-full ${share >= 1 ? 'bg-error' : share >= 0.8 ? 'bg-warning' : 'bg-action-primary'}`} style={{ width: `${Math.min(100, share * 100)}%` }} />
        </div>
      )}
    </div>
  );
}

function Month({ usage }: { usage: Usage['monthToDate'] }) {
  const top = Math.max(usage.shareOfTokenCap ?? 0, usage.shareOfCostCap ?? 0);
  return (
    <section aria-labelledby="usage-month" className="mb-6">
      <h2 id="usage-month" className="mb-3 text-heading-3 text-text-primary">
        {s.monthTitle}
      </h2>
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
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Meter label={s.tokens} value={formatTokens(usage.tokens)} share={usage.shareOfTokenCap} cap={usage.monthlyTokenCap === null ? null : formatTokens(usage.monthlyTokenCap)} />
        <Meter label={s.cost} value={formatUsd(usage.costUsd)} share={usage.shareOfCostCap} cap={usage.monthlyCostCapUsd === null ? null : formatUsd(usage.monthlyCostCapUsd)} />
      </div>
    </section>
  );
}

export function AiUsage({ tenantId }: { tenantId: string }) {
  const [granularity, setGranularity] = useState<'day' | 'month'>('day');
  const usage = useUsage(tenantId, granularity);
  const data = usage.data;

  return (
    <>
      <PageHeader
        title={s.title}
        meta={s.meta}
        actions={
          <Link to="/admin/ai-caps" className="text-label text-text-link underline">
            {s.setCaps}
          </Link>
        }
      />
      {usage.isPending && (
        <div role="status">
          <SkeletonText lines={5} />
        </div>
      )}
      {usage.isError && <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void usage.refetch()} />}
      {data && (
        <>
          <Month usage={data.monthToDate} />
          <div className="mb-3 flex items-center gap-3">
            <span className="text-label text-text-muted">{s.granularity}</span>
            <SegmentedControl
              aria-label={s.granularity}
              value={granularity}
              onChange={(v) => setGranularity(v as 'day' | 'month')}
              options={[
                { value: 'day', label: s.day },
                { value: 'month', label: s.month },
              ]}
            />
          </div>
          {data.buckets.length === 0 ? (
            <EmptyState headingLevel={2} icon={<BarChart3 className="size-5" />} title={s.emptyTitle} description={s.emptyBody} />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-border-default bg-bg-surface shadow-sm">
              <table className="w-full text-left text-body">
                <caption className="sr-only">{s.tableCaption(data.granularity)}</caption>
                <thead>
                  <tr className="bg-bg-subtle">
                    <th scope="col" className={th}>{s.period[data.granularity]}</th>
                    <th scope="col" className={`${th} text-right`}>{s.tokens}</th>
                    <th scope="col" className={`${th} text-right`}>{s.cost}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.buckets.map((b) => (
                    <tr key={b.date} className="border-t border-border-default">
                      <th scope="row" className="px-4 py-2 text-left font-mono font-normal text-text-primary">{formatBucket(b.date, data.granularity)}</th>
                      <td className="px-4 py-2 text-right font-mono tabular-nums text-text-primary">{formatTokens(b.tokens)}</td>
                      <td className="px-4 py-2 text-right font-mono tabular-nums text-text-primary">{formatUsd(b.costUsd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}
