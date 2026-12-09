import { useEffect, useState, type FormEvent } from 'react';
import { Link } from '@tanstack/react-router';
import { TriangleAlert } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonText } from '@/components/ui/skeleton';
import { ToastProvider, useToast } from '@/components/ui/toast';
import { CapsRejected, useCaps, useSaveCaps, type CapsStatus } from './api';
import { formatTokens, formatUsd } from './format';
import { capsStrings as s } from './strings';

const field = 'h-9 w-full rounded-md border border-border-default bg-bg-surface px-3 font-mono text-body text-text-primary aria-[invalid=true]:border-error-border';

// Empty means no limit; anything else must be a positive number.
function parseCap(text: string, decimals: number): number | null | 'invalid' {
  const value = text.trim();
  if (value === '') return null;
  const pattern = decimals ? /^\d+(\.\d{1,2})?$/ : /^\d+$/;
  const n = Number(value);
  return pattern.test(value) && n > 0 ? n : 'invalid';
}

function Form({ tenantId, caps }: { tenantId: string; caps: CapsStatus }) {
  const toast = useToast();
  const save = useSaveCaps(tenantId);
  const [tokens, setTokens] = useState(String(caps.monthlyTokenCap ?? ''));
  const [cost, setCost] = useState(String(caps.monthlyCostCapUsd ?? ''));
  const [errors, setErrors] = useState({ tokens: false, cost: false });
  const [formError, setFormError] = useState<string | null>(null);

  // The saved values are the truth: the fields follow a refetch after the save.
  useEffect(() => {
    setTokens(String(caps.monthlyTokenCap ?? ''));
    setCost(String(caps.monthlyCostCapUsd ?? ''));
  }, [caps.monthlyTokenCap, caps.monthlyCostCapUsd]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const monthlyTokenCap = parseCap(tokens, 0);
    const monthlyCostCapUsd = parseCap(cost, 2);
    const next = { tokens: monthlyTokenCap === 'invalid', cost: monthlyCostCapUsd === 'invalid' };
    setErrors(next);
    setFormError(null);
    if (monthlyTokenCap === 'invalid' || monthlyCostCapUsd === 'invalid') return;
    save.mutate(
      { monthlyTokenCap, monthlyCostCapUsd },
      {
        onSuccess: () => toast.success(s.saved),
        onError: (e) => setFormError(e instanceof CapsRejected ? s.rejected : s.failed),
      },
    );
  };

  const input = (id: string, label: string, value: string, set: (v: string) => void, invalid: boolean, message: string) => (
    <div>
      <label htmlFor={id} className="text-label text-text-primary">
        {label}
      </label>
      <input id={id} inputMode="decimal" value={value} onChange={(e) => set(e.target.value)} aria-invalid={invalid} aria-describedby={`${id}-hint`} autoComplete="off" className={`mt-1 ${field}`} />
      <p id={`${id}-hint`} className={`mt-1 text-caption ${invalid ? 'text-error-fg' : 'text-text-muted'}`}>
        {invalid ? message : s.hint}
      </p>
    </div>
  );

  return (
    <form onSubmit={submit} noValidate className="max-w-xl rounded-lg border border-border-default bg-bg-surface p-4 shadow-sm">
      <div className="grid gap-4">
        {input('cap-tokens', s.tokenCap, tokens, setTokens, errors.tokens, s.invalid)}
        {input('cap-cost', s.costCap, cost, setCost, errors.cost, s.invalidCost)}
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

function Screen({ tenantId }: { tenantId: string }) {
  const caps = useCaps(tenantId);
  const data = caps.data;
  return (
    <>
      <PageHeader
        title={s.title}
        meta={s.meta}
        actions={
          <Link to="/admin/ai-usage" className="text-label text-text-link underline">
            {s.usage}
          </Link>
        }
      />
      {caps.isPending && (
        <div role="status">
          <SkeletonText lines={4} />
        </div>
      )}
      {caps.isError && <ErrorState title={s.loadFailedTitle} description={s.loadFailedBody} retryLabel={s.retry} onRetry={() => void caps.refetch()} />}
      {data && (
        <>
          {data.warning && (
            <Alert className="mb-4 max-w-xl" status="warning" icon={<TriangleAlert className="size-5" />} title={s.warningTitle}>
              {s.warningBody}
            </Alert>
          )}
          <p className="mb-4 text-body text-text-secondary">{s.usedSoFar(formatTokens(data.monthToDateTokens), formatUsd(data.monthToDateCostUsd))}</p>
          <Form tenantId={tenantId} caps={data} />
        </>
      )}
    </>
  );
}

export function AiCaps({ tenantId }: { tenantId: string }) {
  return (
    <ToastProvider>
      <Screen tenantId={tenantId} />
    </ToastProvider>
  );
}
