import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiJson } from '@/api/client';

export type PrebuiltState = 'none' | 'pending' | 'created' | 'failed';

export const prebuiltKey = (tenantId: string) => ['admin', 'prebuilt-dashboards', tenantId] as const;

export const usePrebuiltDashboards = (tenantId: string) =>
  useQuery({
    queryKey: prebuiltKey(tenantId),
    queryFn: () => apiJson<{ state: PrebuiltState }>('/api/admin/prebuilt-dashboards'),
    retry: false,
    // After a retry the job runs on the server: poll until it ends.
    refetchInterval: (q) => (q.state.data?.state === 'pending' ? 15000 : false),
  });

export function useRetryPrebuiltDashboards(tenantId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiJson<{ state: 'pending' }>('/api/admin/prebuilt-dashboards/retry', {
        method: 'POST',
      }),
    // An older GET in flight must not overwrite the pending state that the retry sets.
    onMutate: () => client.cancelQueries({ queryKey: prebuiltKey(tenantId) }),
    onSuccess: (data) => client.setQueryData(prebuiltKey(tenantId), data),
    // A 409 means a job is already open: the server state is the truth.
    onError: () => client.invalidateQueries({ queryKey: prebuiltKey(tenantId) }),
  });
}
