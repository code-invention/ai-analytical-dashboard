import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';
import { useMe } from '@/api/me';

export interface RiskThresholds {
  overdueSharePercent: number;
  sprintCompletionPercent: number;
}

export interface AtRiskProject {
  projectId: string;
  projectName: string;
  rules: { rule: 'overdue_issues' | 'sprint_completion'; text: string; measuredPercent: number; thresholdPercent: number }[];
}

const THRESHOLDS = '/api/settings/risk-thresholds';
// The tenant is part of every key: a tenant switch never shows the data of the previous tenant.
const thresholdsKey = (tenantId: string) => ['settings', 'risk-thresholds', tenantId] as const;
const atRiskKey = (tenantId: string) => ['projects', 'at-risk', tenantId] as const;

// Empty until /api/me has answered; the queries wait for it.
export function useActiveTenantId(): string {
  const me = useMe();
  return me.data && 'activeTenant' in me.data ? me.data.activeTenant.id : '';
}

export const useRiskThresholds = (tenantId: string) =>
  useQuery({
    queryKey: thresholdsKey(tenantId),
    queryFn: () => apiJson<RiskThresholds>(THRESHOLDS),
    enabled: tenantId !== '',
    retry: false,
  });

export const useAtRisk = (tenantId: string) =>
  useQuery({
    queryKey: atRiskKey(tenantId),
    enabled: tenantId !== '',
    queryFn: async () => (await apiJson<{ projects: AtRiskProject[] }>('/api/projects/at-risk')).projects,
    retry: false,
  });

export class ThresholdsRejected extends Error {}

// The keys of the tenant the form belongs to are invalidated, also when the user has switched since.
export function useSaveRiskThresholds(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (values: RiskThresholds) => {
      const response = await apiFetch(THRESHOLDS, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(values),
      });
      if (response.status === 422) throw new ThresholdsRejected();
      if (!response.ok) throw new ApiError(response.status, THRESHOLDS);
      return (await response.json()) as RiskThresholds;
    },
    onSuccess: () => {
      // The flags and the Client 360 word follow the new thresholds.
      void queryClient.invalidateQueries({ queryKey: thresholdsKey(tenantId) });
      void queryClient.invalidateQueries({ queryKey: atRiskKey(tenantId) });
    },
  });
}
