import { useEffect, useState, type RefObject } from 'react';
import { TriangleAlert } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { COLUMN_TYPES, UploadError, useConfirmMapping, useProposal, type ColumnType, type MappingConfirmed } from './api';
import { problemsFromError, toConfirmBody, toRows, validateRows, type Problems, type Row } from './confirm';
import { uploadStrings as s } from './strings';

const control = 'block h-9 w-full min-w-32 rounded-md border border-border-control bg-bg-surface px-3 disabled:bg-bg-muted disabled:text-text-disabled';
const th = 'px-3 py-2 text-left text-label text-text-secondary';

function Gone({ status, onBack }: { status: number; onBack: () => void }) {
  const missing = status === 404;
  return (
    <Alert
      status="error"
      title={missing ? s.notFoundTitle : s.goneTitle}
      action={
        <Button variant="secondary" size="sm" onClick={onBack}>
          {s.backToUpload}
        </Button>
      }
    >
      {missing ? s.notFoundBody : s.goneBody}
    </Alert>
  );
}

export function MappingStep({
  uploadId,
  headingRef,
  onBack,
  onDone,
}: {
  uploadId: string;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onBack: () => void;
  onDone: (result: MappingConfirmed, rows: Row[]) => void;
}) {
  const proposal = useProposal(uploadId);
  const confirm = useConfirmMapping(uploadId);
  const [edited, setEdited] = useState<Row[] | null>(null);
  const [problems, setProblems] = useState<Problems | null>(null);
  const rows = edited ?? (proposal.data ? toRows(proposal.data.columns) : []);

  // The focus goes to the first marked column, or to the table message, after a failed confirm.
  useEffect(() => {
    if (!problems) return;
    const first = rows.find((r) => problems.byColumn.has(r.index));
    const target = first ? document.getElementById(`col-${first.index}-name`) : document.getElementById('mapping-problem');
    target?.focus();
    // Only a new set of problems moves the focus, not each edit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [problems]);

  // A 404 or 409 removes the focused button: the focus goes to the heading of the step.
  const failedStatus = (proposal.error ?? confirm.error) instanceof UploadError ? ((proposal.error ?? confirm.error) as UploadError).status : 0;
  const isGone = failedStatus === 404 || failedStatus === 409;
  useEffect(() => {
    if (isGone) headingRef.current?.focus();
  }, [isGone, headingRef]);

  function change(index: number, patch: Partial<Row>) {
    setEdited(rows.map((r) => (r.index === index ? { ...r, ...patch } : r)));
  }

  function submit() {
    const found = validateRows(rows);
    if (found.byColumn.size > 0 || found.general) {
      setProblems(found);
      return;
    }
    setProblems(null);
    confirm.mutate(toConfirmBody(rows), {
      onSuccess: (result) => onDone(result, rows),
      onError: (error) => {
        if (error instanceof UploadError && error.status === 422) setProblems(problemsFromError(error));
        else setProblems(null);
      },
    });
  }

  const failure = proposal.error ?? confirm.error;
  const gone = failure instanceof UploadError && (failure.status === 404 || failure.status === 409) ? failure : null;
  // A 422 (unreadable file) fails again on a retry: only the way back helps.
  const unreadable = proposal.error instanceof UploadError && proposal.error.status === 422;
  const general = problems?.general ?? (confirm.isError && !gone && !problems ? s.confirmFailed : null);

  return (
    <section aria-labelledby="mapping-heading">
      <h3 id="mapping-heading" ref={headingRef} tabIndex={-1} className="mb-3 text-label text-text-primary">
        {s.proposalHeading}
      </h3>
      {gone && <Gone status={gone.status} onBack={onBack} />}
      {!gone && proposal.isPending && (
        <div role="status">
          <span className="sr-only">{s.proposalLoading}</span>
          <SkeletonCard lines={4} />
        </div>
      )}
      {!gone && proposal.isError && (
        <div className="space-y-3">
          {unreadable ? (
            <ErrorState title={s.unreadableTitle} description={(proposal.error as UploadError).detail ?? s.uploadRejected} />
          ) : (
            <ErrorState
              title={s.proposalFailedTitle}
              description={s.proposalFailedBody}
              retryLabel={s.retry}
              onRetry={() => void proposal.refetch()}
            />
          )}
          <Button variant="secondary" onClick={onBack}>
            {s.backToUpload}
          </Button>
        </div>
      )}
      {!gone && proposal.isSuccess && (
        <div className="space-y-4">
          <p className="text-body text-text-secondary">{s.proposalIntro}</p>
          {proposal.data.note && <Alert status="info" title={proposal.data.note} />}
          {general && (
            <p id="mapping-problem" role="alert" tabIndex={-1} className="flex items-center gap-1.5 text-body text-error-fg">
              <span aria-hidden="true">&#9888;</span>
              {general}
            </p>
          )}
          {problems && problems.byColumn.size > 0 && <p className="text-body text-error-fg">{s.fixErrors}</p>}
          <div
            role="region"
            aria-label={s.tableRegion}
            // A scroll region must be reachable by keyboard (WCAG 2.1.1).
            // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
            tabIndex={0}
            className="overflow-x-auto rounded-lg border border-border-default bg-bg-surface shadow-sm"
          >
            <table className="w-full min-w-200 border-collapse text-body">
              <caption className="sr-only">{s.tableLabel}</caption>
              <thead className="bg-bg-subtle">
                <tr>
                  <th scope="col" className={th}>{s.colSource}</th>
                  <th scope="col" className={th}>{s.colKeep}</th>
                  <th scope="col" className={th}>{s.colName}</th>
                  <th scope="col" className={th}>{s.colType}</th>
                  <th scope="col" className={th}>{s.colNotes}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const error = problems?.byColumn.get(r.index);
                  const ids = [r.warning ? `col-${r.index}-warning` : '', error ? `col-${r.index}-error` : ''].filter(Boolean).join(' ');
                  return (
                    <tr key={r.index} className="border-t border-border-default align-top">
                      <th scope="row" className="px-3 py-2 text-left font-medium">
                        {r.header}
                      </th>
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          aria-label={s.keepLabel(r.header)}
                          checked={!r.drop}
                          onChange={(e) => change(r.index, { drop: !e.target.checked })}
                          className="size-5"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          id={`col-${r.index}-name`}
                          aria-label={s.nameLabel(r.header)}
                          value={r.name}
                          disabled={r.drop}
                          maxLength={63}
                          aria-invalid={error ? true : undefined}
                          aria-describedby={ids || undefined}
                          onChange={(e) => change(r.index, { name: e.target.value })}
                          className={`${control} ${error ? 'border-error' : ''}`}
                        />
                        {error && (
                          <p id={`col-${r.index}-error`} className="mt-1 flex items-start gap-1.5 text-caption text-error-fg">
                            <span aria-hidden="true">&#9888;</span>
                            <span>
                              <span className="sr-only">{s.errorLabel}: </span>
                              {error}
                            </span>
                          </p>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        <select
                          id={`col-${r.index}-type`}
                          aria-label={s.typeLabel(r.header)}
                          value={r.type}
                          disabled={r.drop}
                          onChange={(e) => change(r.index, { type: e.target.value as ColumnType })}
                          className={control}
                        >
                          {COLUMN_TYPES.map((t) => (
                            <option key={t} value={t}>
                              {s.types[t]}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-3 py-2 text-caption">
                        {r.drop ? (
                          <span className="text-text-secondary">{s.dropped}</span>
                        ) : (
                          r.warning && (
                            <span
                              id={`col-${r.index}-warning`}
                              className="inline-flex items-start gap-1.5 rounded-md border border-warning-border bg-warning-bg px-2 py-1 text-warning-fg"
                            >
                              <TriangleAlert aria-hidden="true" className="mt-0.5 size-3.5 shrink-0" />
                              <span>
                                <span className="font-medium">{s.warningLabel}: </span>
                                {r.warning}
                              </span>
                            </span>
                          )
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={submit} disabled={confirm.isPending}>
              {s.confirm}
            </Button>
            <Button variant="secondary" onClick={onBack}>
              {s.backToUpload}
            </Button>
          </div>
          <p role="status" className="text-body text-text-secondary">
            {confirm.isPending ? s.saving : ''}
          </p>
        </div>
      )}
    </section>
  );
}
