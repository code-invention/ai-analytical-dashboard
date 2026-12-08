import { useState } from 'react';
import { Link2 } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { ApiError, useDecideSuggestion, useSuggestions } from './api';
import { mappingStrings as s } from './strings';

const TH = 'px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary';
const LIVE = 'mb-4 rounded-md border px-4 py-2 text-body empty:hidden';

export function ClientMapping() {
  const suggestions = useSuggestions();
  const decide = useDecideSuggestion();
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const failed = (err: unknown) => {
    setNotice('');
    setError(
      err instanceof ApiError && err.status === 409
        ? s.decided
        : err instanceof ApiError && err.status === 404
          ? s.gone
          : s.failed,
    );
  };

  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      {/* Both live regions stay mounted, so a screen reader announces each change (WCAG 4.1.3). */}
      <div role="status" className={`${LIVE} border-success-border bg-success-bg text-success-fg`}>
        {notice}
      </div>
      <div role="alert" className={`${LIVE} border-error-border bg-error-bg text-error-fg`}>
        {error}
      </div>
      <section aria-labelledby="suggestions-heading">
        <h2 id="suggestions-heading" className="mb-3 text-heading-2 text-text-primary">
          {s.suggestionsTitle}
        </h2>
        {suggestions.isPending && (
          <div role="status">
            <SkeletonText lines={3} />
          </div>
        )}
        {suggestions.isError && (
          <ErrorState
            title={s.loadFailedTitle}
            description={s.loadFailedBody}
            onRetry={() => void suggestions.refetch()}
          />
        )}
        {suggestions.isSuccess && suggestions.data.length === 0 && (
          <EmptyState
            compact
            icon={<Link2 className="size-5" />}
            title={s.suggestionsEmpty}
            description={s.suggestionsEmptyBody}
          />
        )}
        {suggestions.isSuccess && suggestions.data.length > 0 && (
          <div className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm">
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.suggestionsCaption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {[s.columnSource, s.columnClient, s.columnConfidence, s.columnReason, s.columnActions].map((c) => (
                    <th key={c} scope="col" className={TH}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {suggestions.data.map((sg) => {
                  const record = sg.sourceRecord.name;
                  const client = sg.aiadRecord.name;
                  const act = (action: 'confirm' | 'reject') =>
                    decide.mutate(
                      { id: sg.id, action },
                      {
                        onSuccess: () => {
                          setError('');
                          setNotice(action === 'confirm' ? s.confirmed(record, client) : s.rejected(record));
                        },
                        onError: failed,
                      },
                    );
                  return (
                    <tr key={sg.id} className="border-t border-border-default">
                      <td className="px-4 py-3">
                        <Badge kind="tag">{s.source(sg.sourceRecord.source)}</Badge>{' '}
                        <span className="text-label">{record}</span>
                      </td>
                      <td className="px-4 py-3 text-label">{client}</td>
                      <td className="px-4 py-3 font-mono tabular-nums">{s.confidence(sg.confidence)}</td>
                      <td className="px-4 py-3 text-text-secondary">{sg.reason}</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            disabled={decide.isPending}
                            aria-label={s.confirmLabel(record, client)}
                            onClick={() => act('confirm')}
                          >
                            {s.confirm}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={decide.isPending}
                            aria-label={s.rejectLabel(record, client)}
                            onClick={() => act('reject')}
                          >
                            {s.reject}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
