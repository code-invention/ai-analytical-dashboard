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
      <p>
        <span className="text-text-secondary">{strings.tenantLabel}: </span>
        <strong>{me.activeTenant.name}</strong>
      </p>
    );
  }
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-text-secondary">
        {strings.tenantLabel}
      </label>
      <select
        id={id}
        value={me.activeTenant.id}
        disabled={switchTenant.isPending}
        onChange={(e) => switchTenant.mutate(e.target.value)}
        className="rounded-xs border border-border-control px-2 py-1"
      >
        {me.tenants.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
      {switchTenant.isError && <span role="alert">{strings.tenantSwitchFailed}</span>}
    </div>
  );
}
