import { useRef, useState, type FormEvent, type ReactNode } from 'react';
import { CircleAlert, Clock, Target } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { IconTile } from '@/components/ui/icon-tile';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { ThresholdsRejected, useActiveTenantId, useRiskThresholds, useSaveRiskThresholds, type RiskThresholds } from './api';
import { riskStrings as s } from './strings';

const field =
  'h-12 w-full rounded-md border border-border-control bg-bg-surface pl-3 pr-9 text-metric-sm text-text-primary shadow-xs hover:border-border-strong aria-[invalid=true]:border-error aria-[invalid=true]:ring-3 aria-[invalid=true]:ring-error-bg';

// The API takes 1 to 100 with at most two decimals.
export function parsePercent(text: string): number | null {
  const value = text.trim();
  const n = Number(value);
  return /^\d+(\.\d{1,2})?$/.test(value) && n >= 1 && n <= 100 ? n : null;
}

function Form({ tenantId, saved }: { tenantId: string; saved: RiskThresholds }) {
  const toast = useToast();
  const save = useSaveRiskThresholds(tenantId);
  const [overdue, setOverdue] = useState(String(saved.overdueSharePercent));
  const [completion, setCompletion] = useState(String(saved.sprintCompletionPercent));
  const [errors, setErrors] = useState({ overdue: false, completion: false });
  const overdueRef = useRef<HTMLInputElement>(null);
  const completionRef = useRef<HTMLInputElement>(null);
  const [formError, setFormError] = useState<string | null>(null);

  // New saved values (a save, a refetch) replace the typed values. The check runs in the render, not in an
  // effect: the fields then never show one frame of the old values.
  const savedKey = `${saved.overdueSharePercent}|${saved.sprintCompletionPercent}`;
  const [shownKey, setShownKey] = useState(savedKey);
  if (shownKey !== savedKey) {
    setShownKey(savedKey);
    setOverdue(String(saved.overdueSharePercent));
    setCompletion(String(saved.sprintCompletionPercent));
  }

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const o = parsePercent(overdue);
    const c = parsePercent(completion);
    setErrors({ overdue: o === null, completion: c === null });
    setFormError(null);
    if (o === null || c === null) {
      // The error is read through aria-describedby once the field has focus.
      (o === null ? overdueRef : completionRef).current?.focus();
      return;
    }
    save.mutate(
      { overdueSharePercent: o, sprintCompletionPercent: c },
      {
        onSuccess: () => toast.success(s.saved),
        onError: (e) => setFormError(e instanceof ThresholdsRejected ? s.rejected : s.failed),
      },
    );
  };

  const rule = (
    id: string,
    label: string,
    hint: string,
    value: string,
    set: (v: string) => void,
    invalid: boolean,
    ref: React.Ref<HTMLInputElement>,
    side: 'above' | 'below',
    icon: ReactNode,
  ) => (
    <div className="flex flex-col rounded-lg border border-border-default bg-bg-surface p-5 shadow-card">
      <div className="mb-4 flex items-center gap-3">
        <IconTile tone="orange" size="md">
          {icon}
        </IconTile>
        <label htmlFor={id} className="text-subhead text-text-primary">
          {label}
        </label>
      </div>
      <div className="relative w-40">
        <input
          ref={ref}
          id={id}
          inputMode="decimal"
          value={value}
          onChange={(e) => set(e.target.value)}
          aria-invalid={invalid}
          aria-describedby={`${id}-hint`}
          autoComplete="off"
          className={field}
        />
        <span aria-hidden="true" className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 font-mono text-body text-text-muted">
          %
        </span>
      </div>
      <ThresholdScale value={parsePercent(value)} side={side} />
      <p id={`${id}-hint`} className={`mt-4 flex items-center gap-1.5 text-caption ${invalid ? 'text-error-fg' : 'text-text-secondary'}`}>
        {invalid && <CircleAlert aria-hidden="true" className="size-3.5 shrink-0" />}
        {invalid ? s.invalid : hint}
      </p>
    </div>
  );

  return (
    <form onSubmit={submit} noValidate className="max-w-4xl">
      <div className="grid gap-5 md:grid-cols-2">
        {rule('risk-overdue', s.overdueLabel, s.overdueHint, overdue, setOverdue, errors.overdue, overdueRef, 'above', <Clock strokeWidth={1.75} />)}
        {rule('risk-completion', s.completionLabel, s.completionHint, completion, setCompletion, errors.completion, completionRef, 'below', <Target strokeWidth={1.75} />)}
      </div>
      {formError && (
        <p role="alert" className="mt-4 text-body text-error-fg">
          {formError}
        </p>
      )}
      <div className="mt-5">
        <Button type="submit" loading={save.isPending}>
          {s.save}
        </Button>
      </div>
    </form>
  );
}

// A picture of the rule: the part of the scale from 0 to 100 that flags a project. It follows the typed value.
function ThresholdScale({ value, side }: { value: number | null; side: 'above' | 'below' }) {
  const at = value ?? 0;
  const zone = side === 'above' ? { left: `${at}%`, right: '0%' } : { left: '0%', right: `${100 - at}%` };
  return (
    <div aria-hidden="true" className="mt-5">
      <div className="relative h-2 rounded-full bg-chart-track">
        {value !== null && (
          <>
            <span className="absolute inset-y-0 rounded-full bg-warning" style={zone} />
            <span
              className="absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-bg-surface bg-text-primary shadow-sm"
              style={{ left: `${at}%` }}
            />
          </>
        )}
      </div>
      <div className="mt-2 flex justify-between font-mono text-overline text-text-muted">
        <span>0</span>
        <span>50</span>
        <span>100</span>
      </div>
    </div>
  );
}

export function RiskSettings() {
  const tenantId = useActiveTenantId();
  const q = useRiskThresholds(tenantId);
  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      {q.isPending && (
        <div role="status" aria-busy="true" className="grid max-w-4xl gap-5 md:grid-cols-2">
          <span className="sr-only">Loading…</span>
          <Skeleton className="h-56" />
          <Skeleton className="h-56" />
        </div>
      )}
      {q.isError && <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void q.refetch()} />}
      {/* The key resets the typed values on a tenant switch. */}
      {q.data && <Form key={tenantId} tenantId={tenantId} saved={q.data} />}
    </>
  );
}
