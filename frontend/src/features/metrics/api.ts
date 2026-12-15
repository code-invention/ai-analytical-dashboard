import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiJson } from '@/api/client';

export { ApiError } from '@/api/client';

export interface Version {
  key: string;
  version: number;
  definitionText: string;
  status: 'draft' | 'approved';
  createdBy: string;
  createdAt: string;
  approvedBy: string | null;
  approverName: string | null;
  approvedAt: string | null;
}

export interface MetricSummary {
  key: string;
  definition_status: 'draft' | 'approved';
  version: number | null;
  definitionText: string | null;
  approvedBy: string | null;
  approverName: string | null;
  approvedAt: string | null;
  latestVersion: number | null;
  pendingDraft: boolean;
  // In the list only: the metric has a time axis, so a comparison period applies (REQ-034).
  supportsCompare?: boolean;
}

export interface MetricDetail extends MetricSummary {
  versions: Version[];
}

const listKey = ['metrics'] as const;

export function useMetrics() {
  return useQuery({
    queryKey: listKey,
    queryFn: () => apiJson<MetricSummary[]>('/api/metrics'),
    retry: false,
  });
}

export function useMetric(key: string) {
  return useQuery({
    queryKey: ['metrics', key],
    queryFn: () => apiJson<MetricDetail>(`/api/metrics/${key}`),
    retry: false,
  });
}

// A write changes both the list (status label) and the detail, so refetch every metrics query.
function useInvalidatingPost<T>(path: (arg: T) => string, body?: (arg: T) => unknown) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (arg: T) => {
      const payload = body?.(arg);
      return apiJson(path(arg), {
        method: 'POST',
        ...(payload === undefined
          ? {}
          : {
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(payload),
            }),
      });
    },
    onSuccess: () => client.invalidateQueries({ queryKey: listKey }),
  });
}

export function useApprove(key: string) {
  return useInvalidatingPost<number>((version) => `/api/metrics/${key}/versions/${version}/approve`);
}

export function useAddDraft(key: string) {
  return useInvalidatingPost<string>(
    () => `/api/metrics/${key}/versions`,
    (definitionText) => ({ definitionText }),
  );
}
