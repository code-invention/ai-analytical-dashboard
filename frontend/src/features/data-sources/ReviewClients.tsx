import { useState } from 'react';
import { Link } from '@tanstack/react-router';
import { Users } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { CreateClientsError, useClientReview, useCreateClients, type ReviewSource } from './api';
import { dataSourcesStrings, reviewStrings as s } from './strings';

function Review({ tenantId, source }: { tenantId: string; source: ReviewSource }) {
  const name = dataSourcesStrings.sourceName(source);
  const toast = useToast();
  const review = useClientReview(tenantId, source);
  const create = useCreateClients(tenantId, source);
  // null = the API preselection; the Admin's first change replaces it.
  const [chosen, setChosen] = useState<Set<string> | null>(null);
  const [summary, setSummary] = useState<string | null>(null);

  // Group members stand together: groups keep the order of their first record, members sort by name.
  const fetched = review.data ?? [];
  const groupOrder = new Map<string, number>();
  for (const r of fetched) if (!groupOrder.has(r.group)) groupOrder.set(r.group, groupOrder.size);
  const records = [...fetched].sort(
    (a, b) => groupOrder.get(a.group)! - groupOrder.get(b.group)! || a.name.localeCompare(b.name),
  );
  // A refetch can remove a record: the count and the POST hold only the records that the list shows.
  const shown = new Set(records.map((r) => r.sourceId));
  const selected = chosen
    ? new Set([...chosen].filter((id) => shown.has(id)))
    : new Set(records.filter((r) => r.selected).map((r) => r.sourceId));
  const groupSize = new Map<string, number>();
  for (const r of records) groupSize.set(r.group, (groupSize.get(r.group) ?? 0) + 1);
  const firstOfGroup = new Set<string>();
  const seen = new Set<string>();
  for (const r of records) {
    if (seen.has(r.group)) continue;
    seen.add(r.group);
    firstOfGroup.add(r.sourceId);
  }

  const toggle = (id: string) => {
    const next = new Set(selected);
    if (!next.delete(id)) next.add(id);
    setChosen(next);
  };
  const submit = () =>
    create.mutate([...selected], {
      onSuccess: ({ created, unchanged }) => {
        const text = s.summary(created, unchanged);
        setSummary(text);
        setChosen(null);
        toast.success(text);
      },
      onError: (error) => {
        const failure = error instanceof CreateClientsError ? error : null;
        const text = [
          failure?.status != null && failure.status >= 400 && failure.status < 500 ? s.createRejected : s.createFailed,
          failure && failure.created > 0 ? s.createPartial(failure.created) : null,
        ]
          .filter(Boolean)
          .join(' ');
        if (failure && failure.created > 0) {
          setSummary(text);
          setChosen(null);
        }
        toast.error(text);
      },
    });

  return (
    <>
      <PageHeader title={s.title} meta={s.meta(name)} />
      <Link
        to="/admin/data-sources"
        className="mb-4 inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline"
      >
        {s.back}
      </Link>
      {summary && (
        // The toast of the shell announces the result; the summary stays plain text.
        <p className="mb-4 text-body text-text-primary">
          {summary}
        </p>
      )}
      {review.isPending && (
        <div role="status">
          <SkeletonText lines={5} />
        </div>
      )}
      {review.isError && (
        <ErrorState
          title={s.loadFailedTitle}
          description={s.loadFailedBody}
          retryLabel={s.retry}
          onRetry={() => void review.refetch()}
        />
      )}
      {review.isSuccess && records.length === 0 && (
        <EmptyState headingLevel={2} icon={<Users className="size-5" />} title={s.noneTitle} description={s.noneBody} />
      )}
      {review.isSuccess && records.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm">
          <table className="w-full text-left text-body">
            <caption className="sr-only">{s.tableCaption(name)}</caption>
            <thead>
              <tr className="bg-bg-subtle">
                <th scope="col" className="px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary">
                  {s.columnName}
                </th>
              </tr>
            </thead>
            <tbody>
              {records.map((r) => {
                const hintId = `hint-${r.sourceId}`;
                const hint =
                  r.hint?.kind === 'existing_client'
                    ? s.existing(r.hint.clientName)
                    : r.hint?.kind === 'lookalike'
                      ? s.lookalike(r.hint.name)
                      : null;
                const grouped = (groupSize.get(r.group) ?? 0) > 1 && firstOfGroup.has(r.sourceId);
                return (
                  <tr key={r.sourceId} className={`border-t border-border-default ${selected.has(r.sourceId) ? 'bg-bg-brand-subtle' : ''}`}>
                    <td className="px-4 py-3">
                      <label className="flex items-start gap-3">
                        <input
                          type="checkbox"
                          className="mt-0.5 size-6 shrink-0 accent-action-primary"
                          checked={selected.has(r.sourceId)}
                          aria-label={s.selectRecord(r.name)}
                          aria-describedby={hint || grouped ? hintId : undefined}
                          onChange={() => toggle(r.sourceId)}
                        />
                        <span>
                          <span className="text-label text-text-primary">{r.name}</span>
                          {(hint || grouped) && (
                            <span id={hintId} className="block text-caption text-text-secondary">
                              {hint ?? s.groupHint}
                            </span>
                          )}
                        </span>
                      </label>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <div className="flex items-center justify-between border-t border-border-default px-4 py-3">
            <span className="text-caption text-text-muted">{s.selectedCount(selected.size)}</span>
            <Button disabled={selected.size === 0} loading={create.isPending} onClick={submit}>
              {s.create(name)}
            </Button>
          </div>
        </div>
      )}
    </>
  );
}

export function ReviewClients({ tenantId, source }: { tenantId: string; source: ReviewSource }) {
  return <Review tenantId={tenantId} source={source} />;
}
