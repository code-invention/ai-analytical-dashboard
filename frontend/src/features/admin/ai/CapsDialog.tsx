import { useId, useState, type FormEvent } from 'react';
import { Gauge } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { CapsRejected, useSaveCaps, type Caps } from './api';
import { IconTile } from './IconTile';
import { capsStrings as s } from './strings';

const field = 'h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 font-mono text-body text-text-primary aria-[invalid=true]:border-error-border';

// Empty means no limit; anything else must be a positive number.
function parseCap(text: string, decimals: number): number | null | 'invalid' {
  const value = text.trim();
  if (value === '') return null;
  const pattern = decimals ? /^\d+(\.\d{1,2})?$/ : /^\d+$/;
  const n = Number(value);
  return pattern.test(value) && n > 0 ? n : 'invalid';
}

// Mounted only while it is open: every opening starts from the saved caps.
export function CapsDialog({ tenantId, caps, onClose }: { tenantId: string; caps: Caps; onClose: () => void }) {
  const toast = useToast();
  const save = useSaveCaps(tenantId);
  const formId = useId();
  const [tokens, setTokens] = useState(String(caps.monthlyTokenCap ?? ''));
  const [cost, setCost] = useState(String(caps.monthlyCostCapUsd ?? ''));
  const [errors, setErrors] = useState({ tokens: false, cost: false });
  const [formError, setFormError] = useState<string | null>(null);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const monthlyTokenCap = parseCap(tokens, 0);
    const monthlyCostCapUsd = parseCap(cost, 2);
    setErrors({ tokens: monthlyTokenCap === 'invalid', cost: monthlyCostCapUsd === 'invalid' });
    setFormError(null);
    if (monthlyTokenCap === 'invalid' || monthlyCostCapUsd === 'invalid') return;
    save.mutate(
      { monthlyTokenCap, monthlyCostCapUsd },
      {
        // The toast region is behind an open dialog: close first.
        onSuccess: () => {
          onClose();
          toast.success(s.saved);
        },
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
    <Dialog
      open
      title={s.title}
      icon={
        <IconTile>
          <Gauge className="size-5" />
        </IconTile>
      }
      onRequestClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" form={formId} loading={save.isPending}>
            {s.save}
          </Button>
        </>
      }
    >
      <form id={formId} onSubmit={submit} noValidate className="grid gap-4">
        <p className="text-text-secondary">{s.intro}</p>
        {input(`${formId}-tokens`, s.tokenCap, tokens, setTokens, errors.tokens, s.invalid)}
        {input(`${formId}-cost`, s.costCap, cost, setCost, errors.cost, s.invalidCost)}
        {formError && (
          <p role="alert" className="text-error-fg">
            {formError}
          </p>
        )}
      </form>
    </Dialog>
  );
}
