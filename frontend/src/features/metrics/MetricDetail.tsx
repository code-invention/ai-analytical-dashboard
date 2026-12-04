import { useState, type FormEvent } from 'react';
import { metricStrings as s, metricLabel } from '@/strings';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { SkeletonCard } from '@/components/ui/skeleton';
import { ApiError, useAddDraft, useApprove, useMetric } from './api';
import { StatusBadge } from './MetricTable';
import { metricCatalogStrings as t } from './strings';

function errorText(error: unknown) {
  if (error instanceof ApiError && error.status === 403) return s.forbidden;
  if (error instanceof ApiError && error.status === 409) return s.conflict;
  return s.actionFailed;
}

function NewDraftForm({ metricKey }: { metricKey: string }) {
  const [text, setText] = useState('');
  const add = useAddDraft(metricKey);
  function submit(event: FormEvent) {
    event.preventDefault();
    add.mutate(text.trim(), { onSuccess: () => setText('') });
  }
  return (
    <form onSubmit={submit} className="mt-6 space-y-2">
      <label htmlFor="new-draft" className="block text-label text-text-primary">
        {s.newDraftLabel}
      </label>
      <textarea
        id="new-draft"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={4000}
        rows={4}
        className="w-full rounded-md border border-border-control p-2 text-body"
      />
      <Button type="submit" variant="secondary" disabled={!text.trim() || add.isPending}>
        {t.addDraft}
      </Button>
      {add.isError && <p role="alert">{errorText(add.error)}</p>}
    </form>
  );
}

const dt = 'text-label text-text-muted';

export function MetricDetail({
  metricKey,
  isAdmin,
  isManagement,
  userId,
}: {
  metricKey: string;
  isAdmin: boolean;
  isManagement: boolean;
  userId: string;
}) {
  const metric = useMetric(metricKey);
  const approve = useApprove(metricKey);
  if (metric.isPending) return <SkeletonCard lines={5} />;
  if (metric.isError) return <p role="alert">{s.loadFailed}</p>;
  const m = metric.data;
  const latest = m.versions.find((v) => v.version === m.latestVersion);
  const draft = latest?.status === 'draft' ? latest : undefined;
  return (
    <Card>
      <section aria-labelledby="metric-title">
        <h2 id="metric-title" className="text-heading-3 text-text-primary">
          {metricLabel(m.key)}
        </h2>
        <p className="font-mono text-code text-text-muted">{m.key}</p>
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-body">
          <dt className={dt}>{s.definition}</dt>
          <dd>{m.definitionText ?? s.noDefinition}</dd>
          <dt className={dt}>{s.version}</dt>
          <dd className="font-mono text-code">{m.version ?? m.latestVersion ?? s.none}</dd>
          <dt className={dt}>{s.status}</dt>
          <dd>
            <StatusBadge status={m.definition_status} />
          </dd>
          <dt className={dt}>{s.approver}</dt>
          <dd>{m.approverName ?? (m.approvedBy ? s.unknownApprover : s.none)}</dd>
          <dt className={dt}>{s.approvalDate}</dt>
          <dd className="font-mono text-code">{m.approvedAt ? m.approvedAt.slice(0, 10) : s.none}</dd>
        </dl>
        {draft && m.pendingDraft && (
          <div className="mt-4 rounded-md border border-border-default p-3">
            <h3 className="text-label text-text-primary">{s.pendingDraftTitle(draft.version)}</h3>
            <p className="mt-1 text-body">{draft.definitionText}</p>
          </div>
        )}
        {m.versions.length > 1 && (
          <div className="mt-4">
            <h3 className="text-label text-text-primary">{t.history}</h3>
            <ul className="mt-2 space-y-1">
              {m.versions.map((v) => (
                <li key={v.version} className="flex items-center gap-2">
                  <span className="font-mono text-code text-text-secondary">v{v.version}</span>
                  <StatusBadge status={v.status} />
                </li>
              ))}
            </ul>
          </div>
        )}
        {/* The backend rejects self-approval (four-eyes), so hide the action from the author. */}
        {draft && isManagement && draft.createdBy !== userId && (
          <Button className="mt-4" disabled={approve.isPending} onClick={() => approve.mutate(draft.version)}>
            {t.approveVersion}
          </Button>
        )}
        {approve.isError && <p role="alert">{errorText(approve.error)}</p>}
        {isAdmin && <NewDraftForm metricKey={m.key} />}
      </section>
    </Card>
  );
}
