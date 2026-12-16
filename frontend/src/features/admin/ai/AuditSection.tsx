import { useState } from 'react';
import { ScrollText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { toneClasses, toneFor } from '@/components/ui/icon-tile';
import { SkeletonText } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';
import { activityValue, emptyFilters, useAudit, useAuditFilterValues, type AuditEvent, type AuditFilters, type AuditFilterValues } from './api';
import { AuditDetail, StatusBadge, stepLabel, toolLabel } from './AuditDetail';
import { formatDateTime, formatTokens } from './format';
import { auditStrings as s } from './strings';

const field = 'h-8 min-w-0 rounded-md border border-border-control bg-bg-surface px-2 text-body text-text-primary';
const th = 'h-9.5 px-4 font-mono text-overline uppercase text-text-muted';
const STEPS = Object.keys(s.steps);

const initials = (name: string | null) =>
  name
    ? name
        .split(/\s+/)
        .slice(0, 2)
        .map((part) => part.charAt(0).toUpperCase())
        .join('')
    : '?';

// One list for the type and the tool: a step alone, or one tool of a step.
function ActivityOptions({ tools }: { tools: AuditFilterValues['tools'] }) {
  return STEPS.map((step) => {
    const names = tools.filter((t) => t.step === step).map((t) => t.name);
    const group = s.stepGroups[step] ?? step;
    if (names.length === 0)
      return (
        <option key={step} value={step}>
          {group}
        </option>
      );
    return (
      <optgroup key={step} label={group}>
        <option value={step}>{s.allOf(group)}</option>
        {names.map((name) => (
          <option key={name} value={activityValue(step, name)}>
            {toolLabel({ step, tool: name })}
          </option>
        ))}
      </optgroup>
    );
  });
}

function Activity({ entry }: { entry: AuditEvent }) {
  // A question shows its text; every other step shows its tool, model or change.
  const detail = entry.step === 'question' ? entry.content : toolLabel(entry);
  const technical = entry.step !== 'question' && entry.step !== 'admin_change';
  return (
    <div className="flex min-w-0 items-baseline gap-2">
      <span className="shrink-0 font-medium text-text-primary">{stepLabel(entry.step)}</span>
      {detail && <span className={cn('truncate text-text-secondary', technical && 'font-mono')}>{detail}</span>}
    </div>
  );
}

export function AuditSection({ tenantId, canSeeContent }: { tenantId: string; canSeeContent: boolean }) {
  const [filters, setFilters] = useState<AuditFilters>(emptyFilters);
  const [openId, setOpenId] = useState<string | null>(null);
  const audit = useAudit(tenantId, filters);
  const values = useAuditFilterValues(tenantId);
  const entries = audit.data?.pages.flatMap((p) => p.items) ?? [];
  const open = entries.find((e) => e.id === openId);
  const filtered = Object.values(filters).some(Boolean);
  const set = (key: keyof AuditFilters) => (event: { target: { value: string } }) => setFilters({ ...filters, [key]: event.target.value });

  return (
    <section aria-labelledby="audit-title" className="overflow-hidden rounded-lg border border-border-default bg-bg-surface">
      <div className="p-5 pb-4">
        <h2 id="audit-title" className="text-heading-3 text-text-primary">
          {s.title}
        </h2>
        <p className="text-caption text-text-muted">{s.meta}</p>
      </div>
      {/* A group, not a form: nothing is sent, each control filters the list at once. */}
      <div role="group" aria-label={s.filtersLabel} className="flex flex-wrap items-center gap-x-3 gap-y-2 border-y border-border-subtle px-5 py-3">
        <select aria-label={s.user} value={filters.userId} onChange={set('userId')} className={cn(field, 'max-w-56')}>
          <option value="">{s.allUsers}</option>
          {values.data?.users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name ?? s.unknownUserOption(u.id)}
            </option>
          ))}
        </select>
        <select aria-label={s.activity} value={filters.activity} onChange={set('activity')} className={cn(field, 'max-w-64')}>
          <option value="">{s.allActivity}</option>
          <ActivityOptions tools={values.data?.tools ?? []} />
        </select>
        <label className="flex items-center gap-2 text-caption text-text-muted">
          {s.from}
          <input type="date" value={filters.from} onChange={set('from')} className={field} />
        </label>
        <label className="flex items-center gap-2 text-caption text-text-muted">
          {s.to}
          <input type="date" value={filters.to} onChange={set('to')} className={field} />
        </label>
        {filtered && (
          <Button type="button" variant="ghost" size="sm" onClick={() => setFilters(emptyFilters)}>
            {s.clear}
          </Button>
        )}
        {values.isError && (
          <span role="status" className="flex items-center gap-1 text-caption text-error-fg">
            {s.filtersFailed}
            <Button type="button" variant="ghost" size="sm" onClick={() => void values.refetch()}>
              {s.retry}
            </Button>
          </span>
        )}
      </div>
      {audit.isPending && (
        <div role="status" className="p-5">
          <SkeletonText lines={5} />
        </div>
      )}
      {audit.isError && !audit.data && (
        <div className="p-5">
          <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void audit.refetch()} />
        </div>
      )}
      {audit.data && entries.length === 0 && (
        <div className="p-5">
          <EmptyState
            compact
            icon={<ScrollText className="size-5" />}
            title={filtered ? s.noMatchTitle : s.emptyTitle}
            description={filtered ? s.noMatchBody : s.emptyBody}
          />
        </div>
      )}
      {audit.data && entries.length > 0 && (
        <div className={cn('overflow-x-auto', audit.isPlaceholderData && 'opacity-60')} aria-busy={audit.isPlaceholderData || undefined}>
          <table className="w-full table-fixed text-left text-body">
            <caption className="sr-only">{s.tableCaption}</caption>
            <thead>
              <tr className="bg-bg-subtle">
                <th scope="col" className={cn(th, 'w-40')}>
                  {s.columns.time}
                </th>
                <th scope="col" className={cn(th, 'w-44')}>
                  {s.columns.user}
                </th>
                <th scope="col" className={th}>
                  {s.columns.activity}
                </th>
                <th scope="col" className={cn(th, 'w-20 text-right')}>
                  {s.columns.tokens}
                </th>
                <th scope="col" className={cn(th, 'w-30')}>
                  {s.columns.status}
                </th>
                <th scope="col" className={cn(th, 'w-22 text-right')}>
                  {s.columns.actions}
                </th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => {
                const at = formatDateTime(e.at);
                const tokens = e.tokensIn + e.tokensOut;
                return (
                  // The row opens on a click; the button is the way for a keyboard and a screen reader.
                  <tr key={e.id} onClick={() => setOpenId(e.id)} className="cursor-pointer border-t border-border-subtle hover:bg-bg-subtle">
                    <td className="whitespace-nowrap px-4 py-3 text-text-secondary">{at}</td>
                    <td className="px-4 py-3">
                      <div className="flex min-w-0 items-center gap-2">
                        <span
                          aria-hidden="true"
                          className={cn(
                            'flex size-6 shrink-0 items-center justify-center rounded-full text-overline font-semibold',
                            // A person keeps one colour on every page; an unknown user stays grey.
                            toneClasses[e.userName ? toneFor(e.userName) : 'neutral'],
                          )}
                        >
                          {initials(e.userName)}
                        </span>
                        <span className="truncate text-text-primary">{e.userName ?? s.unknownUser}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Activity entry={e} />
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-text-secondary">{tokens > 0 && formatTokens(tokens)}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={e.status} />
                    </td>
                    <td className="px-4 py-2 text-right">
                      <Button variant="secondary" size="sm" aria-label={s.openLabel(stepLabel(e.step), at)} onClick={() => setOpenId(e.id)}>
                        {s.open}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {audit.hasNextPage && (
        <div className="flex justify-center border-t border-border-subtle p-3">
          <Button variant="secondary" size="sm" loading={audit.isFetchingNextPage} onClick={() => void audit.fetchNextPage()}>
            {s.loadMore}
          </Button>
        </div>
      )}
      {audit.isFetchNextPageError && (
        <div className="p-5">
          <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void audit.fetchNextPage()} />
        </div>
      )}
      {open && <AuditDetail entry={open} canSeeContent={canSeeContent} onClose={() => setOpenId(null)} />}
    </section>
  );
}
