import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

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
const thresholdsKey = ['settings', 'risk-thresholds'] as const;
const atRiskKey = ['projects', 'at-risk'] as const;

export const useRiskThresholds = () =>
  useQuery({ queryKey: thresholdsKey, queryFn: () => apiJson<RiskThresholds>(THRESHOLDS), retry: false });

export const useAtRisk = () =>
  useQuery({
    queryKey: atRiskKey,
    queryFn: async () => (await apiJson<{ projects: AtRiskProject[] }>('/api/projects/at-risk')).projects,
    retry: false,
  });

export class ThresholdsRejected extends Error {}

export function useSaveRiskThresholds() {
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
      void queryClient.invalidateQueries({ queryKey: thresholdsKey });
      void queryClient.invalidateQueries({ queryKey: atRiskKey });
    },
  });
}
