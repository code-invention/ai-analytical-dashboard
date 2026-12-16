import { useState, type FormEvent, type ReactNode } from 'react';
import { Link } from '@tanstack/react-router';
import { ArrowRight, Check, CircleAlert, CircleCheck, Info } from 'lucide-react';
import { ApiError } from '@/api/client';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { cn } from '@/lib/utils';
import { useChecklist, useSaveChecklist, type Checklist, type ChecklistItem, type ItemKey, type PlannedSource } from './api';
import { itemLink } from './links';
import { onboardingStrings as s } from './strings';

const SOURCES = Object.keys(s.sourceNames) as PlannedSource[];
// The same pattern as the API (onboarding.py _EMAIL), so the field shows the error and not a generic 422.
const EMAIL = /^[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+$/;

const field =
  'mt-1.5 h-9 w-full rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-primary aria-[invalid=true]:border-error-border';
// A checkbox with its label as one click target. A stored review cannot be cleared, so that box is disabled.
const choice =
  'inline-flex min-h-9 cursor-pointer items-center gap-2 rounded-md border border-border-default bg-bg-surface px-3 py-1.5 text-body text-text-primary hover:border-border-strong has-[:checked]:border-action-primary has-[:checked]:bg-bg-brand-subtle has-[:disabled]:cursor-default has-[:disabled]:border-border-default has-[:disabled]:bg-bg-subtle has-[:disabled]:text-text-secondary';

// The words carry the count; the bar only repeats it.
function Progress({ items }: { items: ChecklistItem[] }) {
  const done = items.filter((i) => i.state === 'done').length;
  const total = Math.max(1, items.length);
  return (
    <div className="flex shrink-0 items-center gap-3">
      <span className="whitespace-nowrap text-caption text-text-secondary">{s.progress(done, items.length)}</span>
      <div aria-hidden="true" className="h-1.5 w-20 overflow-hidden rounded-full bg-bg-muted">
        <div className={cn('h-full rounded-full', done === items.length ? 'bg-success' : 'bg-action-primary')} style={{ width: `${(done / total) * 100}%` }} />
      </div>
    </div>
  );
}

function Panel({ heading, hint, items, footer, children }: { heading: string; hint: string; items: ChecklistItem[]; footer?: ReactNode; children: ReactNode }) {
  return (
    <section className="overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 border-b border-border-default px-5 py-4">
        <div className="min-w-0">
          <h2 className="text-heading-3 text-text-primary">{heading}</h2>
          <p className="text-caption text-text-muted">{hint}</p>
        </div>
        <Progress items={items} />
      </div>
      {children}
      {footer}
    </section>
  );
}

// The link text names the page it opens. With `withStep` the accessible name adds the step: several steps open the same page.
function StepLink({ itemKey, withStep = false }: { itemKey: ItemKey; withStep?: boolean }) {
  const link = itemLink[itemKey];
  if (!link) return null;
  const text = s.linkText[link.to];
  return (
    <Link
      {...link}
      aria-label={withStep ? s.goTo(text, s.items[itemKey].title) : undefined}
      className="inline-flex min-h-6 items-center gap-1 rounded-xs text-label text-text-link hover:underline"
    >
      {text}
      <ArrowRight aria-hidden="true" className="size-3.5" />
    </Link>
  );
}

// `blocking` marks a setup item: only an open setup item gets the warning colour, because only it blocks a connection.
function ItemRow({ item, index, blocking = false, children }: { item: ChecklistItem; index: number; blocking?: boolean; children?: ReactNode }) {
  const text = s.items[item.key];
  const done = item.state === 'done';
  return (
    <li className="flex gap-3 border-t border-border-default px-5 py-4 first:border-t-0">
      <span
        aria-hidden="true"
        className={cn(
          'mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border text-caption font-medium',
          done ? 'border-success-border bg-success-bg text-success-fg' : 'border-border-default bg-bg-surface text-text-secondary',
        )}
      >
        {done ? <Check className="size-3.5" /> : index}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-label text-text-primary">{text.title}</p>
            <p className="text-caption text-text-muted">{text.hint}</p>
          </div>
          <Badge className="shrink-0" status={done ? 'success' : blocking ? 'warning' : 'neutral'}>
            {done ? s.done : s.open}
          </Badge>
        </div>
        {children}
      </div>
    </li>
  );
}

// The controls of each setup item sit in the row of that item; one Save stores all of them.
function SetupForm({ tenantId, checklist }: { tenantId: string; checklist: Checklist }) {
  const toast = useToast();
  const save = useSaveChecklist(tenantId);
  const [name, setName] = useState(checklist.contactName);
  const [email, setEmail] = useState(checklist.contactEmail);
  const [planned, setPlanned] = useState<PlannedSource[]>(checklist.plannedSources);
  const [reviewed, setReviewed] = useState(checklist.excludedPagesReviewed);
  const [emailInvalid, setEmailInvalid] = useState(false);
  const [error, setError] = useState<string>();
  const items = checklist.items.filter((i) => i.kind === 'config');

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

  const controls: Partial<Record<ItemKey, ReactNode>> = {
    contact: (
      <div className="mt-3 grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="onboarding-name" className="text-label text-text-primary">
            {s.contactName}
          </label>
          <input id="onboarding-name" value={name} maxLength={200} autoComplete="off" onChange={(e) => setName(e.target.value)} className={field} />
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
            className={field}
          />
          {emailInvalid && (
            <p id="onboarding-email-error" className="mt-1.5 flex items-center gap-1.5 text-caption text-error-fg">
              <CircleAlert aria-hidden="true" className="size-3.5 shrink-0" />
              {s.emailInvalid}
            </p>
          )}
        </div>
      </div>
    ),
    sources: (
      <fieldset className="mt-3">
        <legend className="sr-only">{s.sourcesLegend}</legend>
        <div className="flex flex-wrap gap-2">
          {SOURCES.map((source) => (
            <label key={source} className={choice}>
              <input type="checkbox" className="size-4 shrink-0 accent-action-primary" checked={planned.includes(source)} onChange={() => toggle(source)} />
              {s.sourceNames[source]}
            </label>
          ))}
        </div>
      </fieldset>
    ),
    excludedPages: (
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        {!checklist.excludedPagesReviewed && <StepLink itemKey="excludedPages" />}
        <label className={choice}>
          <input
            type="checkbox"
            className="size-4 shrink-0 accent-action-primary"
            checked={reviewed}
            disabled={checklist.excludedPagesReviewed}
            onChange={(e) => setReviewed(e.target.checked)}
          />
          {s.reviewed}
        </label>
      </div>
    ),
  };

  return (
    <form onSubmit={submit} noValidate>
      <Panel
        heading={s.setupHeading}
        hint={s.setupHint}
        items={items}
        footer={
          <div className="flex flex-wrap items-center justify-end gap-x-4 gap-y-2 border-t border-border-default bg-bg-subtle px-5 py-3">
            {error && (
              <p role="alert" className="mr-auto text-caption text-error-fg">
                {error}
              </p>
            )}
            <Button type="submit" loading={save.isPending}>
              {s.save}
            </Button>
          </div>
        }
      >
        <ul aria-label={s.setupHeading}>
          {items.map((item, i) => (
            <ItemRow key={item.key} item={item} index={i + 1} blocking>
              {controls[item.key]}
            </ItemRow>
          ))}
        </ul>
      </Panel>
    </form>
  );
}

// Every setup item is done and the status is still onboarding: the Entra groups came last, after the last Save.
function FinishBanner({ tenantId }: { tenantId: string }) {
  const toast = useToast();
  const finish = useSaveChecklist(tenantId);
  // An empty save changes no value. The API sets the workspace live when every setup item is done.
  const run = () =>
    finish.mutate(
      {},
      {
        onSuccess: (saved) => {
          if (saved.status === 'live') toast.success(s.finished);
        },
        onError: () => toast.error(s.finishFailed),
      },
    );
  return (
    <Alert
      className="mb-6"
      status="info"
      icon={<Info className="size-5" />}
      title={s.statusFinishTitle}
      action={
        <Button size="sm" loading={finish.isPending} onClick={run}>
          {s.finish}
        </Button>
      }
    >
      <p>{s.statusFinishBody}</p>
    </Alert>
  );
}

function StatusBanner({ tenantId, live, open }: { tenantId: string; live: boolean; open: boolean }) {
  if (!live && !open) return <FinishBanner key={tenantId} tenantId={tenantId} />;
  if (live && !open) {
    return (
      <Alert className="mb-6" status="success" icon={<CircleCheck className="size-5" />} title={s.statusLiveTitle}>
        <p>{s.statusLiveBody}</p>
      </Alert>
    );
  }
  return (
    <Alert className="mb-6" status="warning" icon={<CircleAlert className="size-5" />} title={live ? s.statusLiveOpenTitle : s.statusOnboardingTitle}>
      <p>{live ? s.statusLiveOpenBody : s.statusOnboardingBody}</p>
    </Alert>
  );
}

export function Onboarding({ tenantId }: { tenantId: string }) {
  const list = useChecklist(tenantId);
  const data = list.data;
  const live = data?.status === 'live';
  const open = data ? data.items.some((i) => i.kind === 'config' && i.state === 'open') : false;
  const steps = data ? data.items.filter((i) => i.kind === 'data') : [];
  return (
    <>
      <PageHeader title={s.title} meta={live ? s.metaLive : s.metaOnboarding} />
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
          <StatusBanner tenantId={tenantId} live={live} open={open} />
          <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            {/* The form copies the checklist into state once: a new key per tenant stops it from keeping the values of the previous tenant. */}
            <SetupForm key={tenantId} tenantId={tenantId} checklist={data} />
            <Panel heading={s.stepsHeading} hint={s.stepsHint} items={steps}>
              <ul aria-label={s.stepsHeading}>
                {steps.map((item, i) => (
                  <ItemRow key={item.key} item={item} index={i + 1}>
                    {item.state === 'open' && (
                      <div className="mt-2">
                        <StepLink itemKey={item.key} withStep />
                      </div>
                    )}
                  </ItemRow>
                ))}
              </ul>
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
