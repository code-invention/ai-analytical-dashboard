import { useState, type FormEvent } from 'react';
import { useMe, hasNoAccess } from '@/api/me';
import { metricStrings as s, metricLabel } from '@/strings';
import { Button } from '@/components/ui/button';
import { ApiError, useAddDraft, useApprove, useMetric, useMetrics } from './api';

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
      <label htmlFor="new-draft" className="block font-medium">
        {s.newDraftLabel}
      </label>
      <textarea
        id="new-draft"
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={4000}
        rows={4}
        className="w-full rounded-xs border border-border-control p-2"
      />
      <Button type="submit" variant="outline" disabled={!text.trim() || add.isPending}>
        {s.createDraft}
      </Button>
      {add.isError && <p role="alert">{errorText(add.error)}</p>}
    </form>
  );
}

function MetricDetail({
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
  if (metric.isPending) return <p role="status">{s.loading}</p>;
  if (metric.isError) return <p role="alert">{s.loadFailed}</p>;
  const m = metric.data;
  const latest = m.versions.find((v) => v.version === m.latestVersion);
  const draft = latest?.status === 'draft' ? latest : undefined;
  return (
    <section aria-labelledby="metric-title">
      <h2 id="metric-title" className="text-xl font-semibold">
        {metricLabel(m.key)}
      </h2>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="font-medium">{s.definition}</dt>
        <dd>{m.definitionText ?? s.noDefinition}</dd>
        <dt className="font-medium">{s.version}</dt>
        <dd>{m.version ?? s.none}</dd>
        <dt className="font-medium">{s.status}</dt>
        <dd>{m.definition_status === 'approved' ? s.approved : s.draft}</dd>
        <dt className="font-medium">{s.approver}</dt>
        <dd>{m.approverName ?? (m.approvedBy ? s.unknownApprover : s.none)}</dd>
        <dt className="font-medium">{s.approvalDate}</dt>
        <dd>{m.approvedAt ? m.approvedAt.slice(0, 10) : s.none}</dd>
      </dl>
      {draft && m.pendingDraft && (
        <div className="mt-4 rounded-xs border border-border-default p-3">
          <h3 className="font-medium">{s.pendingDraftTitle(draft.version)}</h3>
          <p className="mt-1">{draft.definitionText}</p>
        </div>
      )}
      {/* The backend rejects self-approval (four-eyes), so hide the action from the author. */}
      {draft && isManagement && draft.createdBy !== userId && (
        <Button className="mt-3" disabled={approve.isPending} onClick={() => approve.mutate(draft.version)}>
          {s.approve}
        </Button>
      )}
      {approve.isError && <p role="alert">{errorText(approve.error)}</p>}
      {isAdmin && <NewDraftForm metricKey={m.key} />}
    </section>
  );
}

export function MetricsScreen() {
  const me = useMe();
  const metrics = useMetrics();
  const [selected, setSelected] = useState<string | null>(null);
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  const roles = user?.roles ?? [];
  if (metrics.isPending) return <p role="status">{s.loading}</p>;
  if (metrics.isError) {
    const denied = metrics.error instanceof ApiError && metrics.error.status === 403;
    return <p role="alert">{denied ? s.forbidden : s.loadFailed}</p>;
  }
  return (
    <>
      <h1 className="text-2xl font-semibold">{s.title}</h1>
      <div className="mt-4 grid gap-8 md:grid-cols-[16rem_1fr]">
        <nav aria-label={s.listLabel}>
          <ul className="space-y-1">
            {metrics.data.map((m) => (
              <li key={m.key}>
                <button
                  type="button"
                  aria-pressed={selected === m.key}
                  onClick={() => setSelected(m.key)}
                  className="flex w-full items-center justify-between rounded-xs px-2 py-1 text-left hover:bg-bg-subtle aria-pressed:bg-bg-muted"
                >
                  <span>{metricLabel(m.key)}</span>
                  <span className="text-sm text-text-secondary">
                    {m.definition_status === 'approved' ? s.approved : s.draft}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        {selected ? (
          <MetricDetail
            key={selected}
            metricKey={selected}
            isAdmin={roles.includes('admin')}
            isManagement={roles.includes('management')}
            userId={user?.userId ?? ''}
          />
        ) : (
          <p>{s.selectPrompt}</p>
        )}
      </div>
    </>
  );
}
