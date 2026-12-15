import { useState, type FormEvent } from 'react';
import { Link } from '@tanstack/react-router';
import { CircleAlert, CircleCheck, CircleDashed, Info } from 'lucide-react';
import { ApiError } from '@/api/client';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { useChecklist, useSaveChecklist, type Checklist, type ChecklistItem, type PlannedSource } from './api';
import { itemLink } from './links';
import { onboardingStrings as s } from './strings';

const SOURCES = Object.keys(s.sourceNames) as PlannedSource[];
// The same pattern as the API (onboarding.py _EMAIL), so the field shows the error and not a generic 422.
const EMAIL = /^[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+$/;

function ItemRow({ item }: { item: ChecklistItem }) {
  const text = s.items[item.key];
  const done = item.state === 'done';
  const link = itemLink[item.key];
  return (
    <li className="flex items-start justify-between gap-4 border-t border-border-default px-4 py-3 first:border-t-0">
      <div className="min-w-0">
        <p className="text-label text-text-primary">{text.title}</p>
        <p className="text-caption text-text-muted">{text.hint}</p>
      </div>
      <div className="flex shrink-0 items-center gap-3">
        {/* An open data step links to its place; the link names the step for screen readers. */}
        {!done && link && (
          <Link
            {...link}
            aria-label={s.goTo(text.title)}
            className="inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline"
          >
            {text.title}
          </Link>
        )}
        <Badge status={done ? 'success' : 'warning'}>
          {done ? <CircleCheck aria-hidden="true" className="size-3.5" /> : <CircleDashed aria-hidden="true" className="size-3.5" />}
          {done ? s.done : s.open}
        </Badge>
      </div>
    </li>
  );
}

function ItemList({ items, label }: { items: ChecklistItem[]; label: string }) {
  return (
    <ul aria-label={label} className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm">
      {items.map((item) => (
        <ItemRow key={item.key} item={item} />
      ))}
    </ul>
  );
}

function DetailsForm({ tenantId, checklist }: { tenantId: string; checklist: Checklist }) {
  const toast = useToast();
  const save = useSaveChecklist(tenantId);
  const [name, setName] = useState(checklist.contactName);
  const [email, setEmail] = useState(checklist.contactEmail);
  const [planned, setPlanned] = useState<PlannedSource[]>(checklist.plannedSources);
  const [reviewed, setReviewed] = useState(checklist.excludedPagesReviewed);
  const [emailInvalid, setEmailInvalid] = useState(false);
  const [error, setError] = useState<string>();

  const toggle = (source: PlannedSource) =>
    setPlanned((list) => (list.includes(source) ? list.filter((x) => x !== source) : [...list, source]));

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = email.trim();
    // An empty email is allowed: the contact item stays open.
    const bad = trimmed !== '' && !EMAIL.test(trimmed);
    setEmailInvalid(bad);
    if (bad) return;
    setError(undefined);
    // A done checkbox cannot turn back: the API refuses a body that re-opens an item.
    save.mutate(
      { contactName: name.trim(), contactEmail: trimmed, plannedSources: planned, excludedPagesReviewed: reviewed },
      {
        onSuccess: (saved) => toast.success(saved.status === 'live' && checklist.status !== 'live' ? s.savedLive : s.saved),
        onError: (e) => setError(e instanceof ApiError && e.status === 422 ? s.saveRejected : s.saveFailed),
      },
    );
  };

  return (
    <form onSubmit={submit} noValidate className="mt-6 rounded-lg border border-border-default bg-bg-surface p-5 shadow-sm">
      <h2 className="mb-4 text-heading-3 text-text-primary">{s.formHeading}</h2>
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <label htmlFor="onboarding-name" className="text-label text-text-primary">
            {s.contactName}
          </label>
          <input
            id="onboarding-name"
            value={name}
            maxLength={200}
            autoComplete="off"
            onChange={(e) => setName(e.target.value)}
            className="mt-2 h-9 w-full rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary"
          />
        </div>
        <div>
          <label htmlFor="onboarding-email" className="text-label text-text-primary">
            {s.contactEmail}
          </label>
          <input
            id="onboarding-email"
            type="email"
            value={email}
            maxLength={254}
            autoComplete="off"
            aria-invalid={emailInvalid}
            aria-describedby={emailInvalid ? 'onboarding-email-error' : undefined}
            onChange={(e) => {
              setEmail(e.target.value);
              setEmailInvalid(false);
            }}
            className="mt-2 h-9 w-full rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary aria-[invalid=true]:border-error-border"
          />
          {emailInvalid && (
            <p id="onboarding-email-error" className="mt-2 flex items-center gap-1.5 text-caption text-error-fg">
              <CircleAlert aria-hidden="true" className="size-3.5" />
              {s.emailInvalid}
            </p>
          )}
        </div>
      </div>
      <fieldset className="mt-4">
        <legend className="text-label text-text-primary">{s.sourcesLegend}</legend>
        <p className="text-caption text-text-muted">{s.sourcesHint}</p>
        <div className="mt-2 flex flex-wrap gap-x-6 gap-y-2">
          {SOURCES.map((source) => (
            <label key={source} className="flex items-center gap-2 text-body text-text-primary">
              <input
                type="checkbox"
                className="size-6 shrink-0 accent-action-primary"
                checked={planned.includes(source)}
                onChange={() => toggle(source)}
              />
              {s.sourceNames[source]}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="mt-4 flex items-center gap-2 text-body text-text-primary">
        <input
          type="checkbox"
          className="size-6 shrink-0 accent-action-primary"
          checked={reviewed}
          disabled={checklist.excludedPagesReviewed}
          onChange={(e) => setReviewed(e.target.checked)}
        />
        {s.reviewed}
      </label>
      {error && (
        <p role="alert" className="mt-3 text-caption text-error-fg">
          {error}
        </p>
      )}
      <div className="mt-5 flex justify-end">
        <Button type="submit" loading={save.isPending}>
          {s.save}
        </Button>
      </div>
    </form>
  );
}

export function Onboarding({ tenantId }: { tenantId: string }) {
  const list = useChecklist(tenantId);
  const data = list.data;
  const open = data ? data.items.some((i) => i.kind === 'config' && i.state === 'open') : false;
  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      {list.isPending && (
        <div role="status">
          <SkeletonText lines={5} />
        </div>
      )}
      {list.isError && (
        <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void list.refetch()} />
      )}
      {data && (
        <>
          {data.status === 'live' && !open ? (
            <Alert className="mb-6" status="success" icon={<Info className="size-5" />} title={s.statusLive} />
          ) : (
            <Alert
              className="mb-6"
              status="warning"
              icon={<CircleAlert className="size-5" />}
              title={data.status === 'live' ? s.statusLiveOpen : open ? s.statusOnboarding : s.statusSaveOnce}
            />
          )}
          <Card className="mb-6" compact>
            <h2 className="mb-3 text-heading-3 text-text-primary">{s.setupHeading}</h2>
            <ItemList label={s.setupHeading} items={data.items.filter((i) => i.kind === 'config')} />
          </Card>
          <Card compact>
            <h2 className="text-heading-3 text-text-primary">{s.stepsHeading}</h2>
            <p className="mb-3 text-caption text-text-muted">{s.stepsHint}</p>
            <ItemList label={s.stepsHeading} items={data.items.filter((i) => i.kind === 'data')} />
          </Card>
          {/* The form copies the checklist into state once: a new key per tenant stops it from keeping the values of the previous tenant. */}
          <DetailsForm key={tenantId} tenantId={tenantId} checklist={data} />
        </>
      )}
    </>
  );
}
