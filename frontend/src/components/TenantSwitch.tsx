import { useId } from 'react';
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
      <p className="rounded-md border border-border-default bg-bg-subtle px-3 py-2 text-body">
        <span className="text-text-secondary">{strings.tenantLabel}: </span>
        <strong>{me.activeTenant.name}</strong>
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-caption text-text-muted">
        {strings.tenantLabel}
      </label>
      <select
        id={id}
        value={me.activeTenant.id}
        disabled={switchTenant.isPending}
        onChange={(e) => switchTenant.mutate(e.target.value)}
        className="h-9 w-full rounded-md border border-border-control bg-bg-surface px-2 text-body"
      >
        {me.tenants.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
      {switchTenant.isError && <span role="alert" className="text-caption text-error-fg">{strings.tenantSwitchFailed}</span>}
    </div>
  );
}
