import { useEffect, useRef, useState, type FormEvent } from 'react';
import { CircleAlert } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { useToast } from '@/components/ui/toast';
import { ThresholdsRejected, useActiveTenantId, useRiskThresholds, useSaveRiskThresholds, type RiskThresholds } from './api';
import { riskStrings as s } from './strings';

const field =
  'h-9 w-full rounded-md border border-border-default bg-bg-surface px-3 font-mono text-body text-text-primary aria-[invalid=true]:border-error aria-[invalid=true]:ring-3 aria-[invalid=true]:ring-error-bg';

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

  useEffect(() => {
    setOverdue(String(saved.overdueSharePercent));
    setCompletion(String(saved.sprintCompletionPercent));
  }, [saved.overdueSharePercent, saved.sprintCompletionPercent]);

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

  const input = (id: string, label: string, hint: string, value: string,
    set: (v: string) => void,
    invalid: boolean,
    ref: React.Ref<HTMLInputElement>,
  ) => (
    <div>
      <label htmlFor={id} className="text-label text-text-primary">
        {label}
      </label>
      <input
        ref={ref}
        id={id}
        inputMode="decimal"
        value={value}
        onChange={(e) => set(e.target.value)}
        aria-invalid={invalid}
        aria-describedby={`${id}-hint`}
        autoComplete="off"
        className={`mt-1 ${field}`}
      />
      <p id={`${id}-hint`} className={`mt-1.5 flex items-center gap-1.5 text-caption ${invalid ? 'text-error-fg' : 'text-text-muted'}`}>
        {invalid && <CircleAlert aria-hidden="true" className="size-3.5 shrink-0" />}
        {invalid ? s.invalid : hint}
      </p>
    </div>
  );

  return (
    <form onSubmit={submit} noValidate className="max-w-xl rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
      <div className="grid gap-4">
        {input('risk-overdue', s.overdueLabel, s.overdueHint, overdue, setOverdue, errors.overdue, overdueRef)}
        {input('risk-completion', s.completionLabel, s.completionHint, completion, setCompletion, errors.completion, completionRef)}
      </div>
      {formError && (
        <p role="alert" className="mt-3 text-body text-error-fg">
          {formError}
        </p>
      )}
      <div className="mt-4">
        <Button type="submit" loading={save.isPending}>
          {s.save}
        </Button>
      </div>
    </form>
  );
}

export function RiskSettings() {
  const tenantId = useActiveTenantId();
  const q = useRiskThresholds(tenantId);
  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      {q.isPending && (
        <div role="status">
          <SkeletonText lines={4} />
        </div>
      )}
      {q.isError && <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void q.refetch()} />}
      {/* The key resets the typed values on a tenant switch. */}
      {q.data && <Form key={tenantId} tenantId={tenantId} saved={q.data} />}
    </>
  );
}
