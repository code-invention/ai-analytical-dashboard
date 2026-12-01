import { useQuery } from '@tanstack/react-query';
import { apiJson } from './client';

export interface SourceFreshness {
  source: string;
  lastSuccessAt: string | null;
  status: 'ok' | 'stale' | 'failed' | 'not_connected';
  message: string;
}

export const freshnessQueryKey = ['freshness'] as const;

// Poll once a minute so the 60-minute warning appears without a reload.
export function useFreshness() {
  return useQuery({
    queryKey: freshnessQueryKey,
    queryFn: () => apiJson<SourceFreshness[]>('/api/freshness'),
    refetchInterval: 60_000,
    retry: false,
  });
}
