import { useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';

export { ApiError } from '@/api/client';

// The list is fixed on the server: one entry for each metric that AIAD calculates (REQ-020).
export interface Metric {
  key: string;
  title: string;
  source: string;
  definitionText: string;
}

export function useMetrics() {
  return useQuery({
    queryKey: ['metrics'],
    queryFn: () => apiJson<Metric[]>('/api/metrics'),
    retry: false,
  });
}
