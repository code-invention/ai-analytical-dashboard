import { useId } from 'react';
import { Building2 } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiJson, setCsrfToken } from '@/api/client';
import { meQueryKey, type Me } from '@/api/me';
import { strings } from '@/strings';

export function TenantSwitch({ me }: { me: Me }) {
  const id = useId();
  const queryClient = useQueryClient();
  const switchTenant = useMutation({
    mutationFn: (tenantId: string) =>
      apiJson<Me & { csrfToken: string }>('/api/me/active-tenant', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tenantId }),
      }),
    onSuccess: async ({ csrfToken, ...next }) => {
      setCsrfToken(csrfToken);
      queryClient.setQueryData(meQueryKey, next);
      // Every other cached answer belongs to the old tenant.
      await queryClient.invalidateQueries({ predicate: (q) => q.queryKey[0] !== meQueryKey[0] });
    },
  });

  if (me.tenants.length < 2) {
    return (
      <p className="flex items-center gap-2.5 rounded-md border border-nav-border bg-nav-raised px-2.5 py-2 text-body">
        <span aria-hidden="true" className="flex size-7 shrink-0 items-center justify-center rounded-sm bg-nav-active text-nav-text">
          <Building2 className="size-4" strokeWidth={1.75} />
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="font-mono text-overline uppercase text-nav-muted">{strings.tenantLabel}</span>
          <strong className="truncate font-medium text-nav-strong">{me.activeTenant.name}</strong>
        </span>
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="px-0.5 font-mono text-overline uppercase text-nav-muted">
        {strings.tenantLabel}
      </label>
      <select
        id={id}
        value={me.activeTenant.id}
        disabled={switchTenant.isPending}
        onChange={(e) => switchTenant.mutate(e.target.value)}
        className="h-9 w-full rounded-md border border-nav-border bg-nav-raised px-2 text-body text-nav-strong hover:border-ink-700"
      >
        {me.tenants.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
      {switchTenant.isError && <span role="alert" className="text-caption text-error-border">{strings.tenantSwitchFailed}</span>}
    </div>
  );
}
