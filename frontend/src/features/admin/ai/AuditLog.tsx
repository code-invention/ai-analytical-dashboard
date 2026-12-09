import { useState, type FormEvent } from 'react';
import { ScrollText } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { emptyFilters, useAudit, type AuditEvent, type AuditFilters } from './api';
import { formatDateTime, formatTokens, formatUsd } from './format';
import { auditStrings as s } from './strings';

const field = 'h-9 w-full min-w-0 rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary';
const th = 'px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary';

// Status is a word plus a dot, never colour alone.
function StatusBadge({ status }: { status: string }) {
  const tone = status === 'ok' ? 'success' : status === 'failed' ? 'error' : 'warning';
  return <Badge status={tone}>{s.status[status] ?? status}</Badge>;
}

function Detail({ entry, canSeeContent, onClose }: { entry: AuditEvent; canSeeContent: boolean; onClose: () => void }) {
  const rows: [string, string][] = [
    [s.columns.time, formatDateTime(entry.at)],
    [s.columns.user, entry.userId],
    [s.columns.step, entry.step],
    [s.columns.tool, entry.tool ?? s.noTool],
    [s.tokensIn, formatTokens(entry.tokensIn)],
    [s.tokensOut, formatTokens(entry.tokensOut)],
    [s.cost, formatUsd(entry.costUsd)],
    [s.duration, s.durationMs(entry.durationMs)],
  ];
  return (
    <section aria-labelledby="audit-detail-title" className="rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <h2 id="audit-detail-title" className="text-heading-3 text-text-primary">
          {s.detailTitle}
        </h2>
        <Button variant="secondary" size="sm" onClick={onClose}>
          {s.close}
        </Button>
      </div>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-body">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-text-muted">{label}</dt>
            <dd className="min-w-0 break-words font-mono text-text-primary">{value}</dd>
          </div>
        ))}
        <dt className="text-text-muted">{s.columns.status}</dt>
        <dd>
          <StatusBadge status={entry.status} />
        </dd>
      </dl>
      <h3 className="mt-4 text-label text-text-primary">{s.content}</h3>
      {entry.content !== null ? (
        <p className="mt-1 whitespace-pre-wrap break-words rounded-md bg-bg-subtle p-3 font-mono text-body text-text-primary">{entry.content}</p>
      ) : (
        <p className="mt-1 text-body text-text-muted">{canSeeContent ? s.noContent : s.noRole}</p>
      )}
    </section>
  );
}

export function AuditLog({ tenantId, canSeeContent }: { tenantId: string; canSeeContent: boolean }) {
  const [draft, setDraft] = useState<AuditFilters>(emptyFilters);
  const [applied, setApplied] = useState<AuditFilters>(emptyFilters);
  const [openId, setOpenId] = useState<string | null>(null);
  const audit = useAudit(tenantId, applied);
  const entries = audit.data?.pages.flatMap((p) => p.items) ?? [];
  const open = entries.find((e) => e.id === openId);

  const apply = (event: FormEvent) => {
    event.preventDefault();
    setApplied(draft);
    setOpenId(null);
  };
  const clear = () => {
    setDraft(emptyFilters);
    setApplied(emptyFilters);
    setOpenId(null);
  };
  const input = (key: keyof AuditFilters, label: string, type = 'text') => (
    <label className="flex min-w-0 flex-col gap-1 text-label text-text-primary">
      {label}
      <input type={type} value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} autoComplete="off" className={field} />
    </label>
  );

  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      <form onSubmit={apply} aria-label={s.filtersLabel} className="mb-6 rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
        <div className="grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-4">
          {input('userId', s.user)}
          {input('tool', s.tool)}
          {input('from', s.from, 'date')}
          {input('to', s.to, 'date')}
        </div>
        <div className="mt-4 flex gap-2">
          <Button type="submit">{s.apply}</Button>
          <Button type="button" variant="secondary" onClick={clear}>
            {s.clear}
          </Button>
        </div>
      </form>
      {audit.isPending && (
        <div role="status">
          <SkeletonText lines={5} />
        </div>
      )}
      {audit.isError && !audit.data && (
        <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void audit.refetch()} />
      )}
      {audit.data && entries.length === 0 && (
        <EmptyState headingLevel={2} icon={<ScrollText className="size-5" />} title={s.emptyTitle} description={s.emptyBody} />
      )}
      {audit.data && entries.length > 0 && (
        <div className="grid grid-cols-1 items-start gap-6 min-[1100px]:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="min-w-0">
            <div className="overflow-x-auto rounded-lg border border-border-default bg-bg-surface shadow-sm">
              <table className="w-full text-left text-body">
                <caption className="sr-only">{s.tableCaption}</caption>
                <thead>
                  <tr className="bg-bg-subtle">
                    {[s.columns.time, s.columns.user, s.columns.step, s.columns.tool, s.columns.status].map((c) => (
                      <th key={c} scope="col" className={th}>
                        {c}
                      </th>
                    ))}
                    <th scope="col" className={`${th} text-right`}>
                      {s.columns.actions}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((e) => (
                    <tr key={e.id} aria-selected={e.id === openId} className={`border-t border-border-default ${e.id === openId ? 'bg-bg-brand-subtle' : ''}`}>
                      <td className="whitespace-nowrap px-4 py-2 text-text-secondary">{formatDateTime(e.at)}</td>
                      <td className="max-w-40 truncate px-4 py-2 font-mono text-text-primary">{e.userId}</td>
                      <td className="px-4 py-2 text-text-primary">{e.step}</td>
                      <td className="px-4 py-2 font-mono text-text-secondary">{e.tool ?? s.noTool}</td>
                      <td className="px-4 py-2">
                        <StatusBadge status={e.status} />
                      </td>
                      <td className="px-4 py-2 text-right">
                        <Button variant="secondary" size="sm" aria-label={s.openLabel(e.step, formatDateTime(e.at))} onClick={() => setOpenId(e.id)}>
                          {s.open}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {audit.hasNextPage && (
              <div className="mt-4 flex justify-center">
                <Button variant="secondary" loading={audit.isFetchingNextPage} onClick={() => void audit.fetchNextPage()}>
                  {s.loadMore}
                </Button>
              </div>
            )}
            {audit.isFetchNextPageError && (
              <div className="mt-4">
                <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void audit.fetchNextPage()} />
              </div>
            )}
          </div>
          {open && <Detail entry={open} canSeeContent={canSeeContent} onClose={() => setOpenId(null)} />}
        </div>
      )}
    </>
  );
}
