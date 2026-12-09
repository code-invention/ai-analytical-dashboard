import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export interface AuditEvent {
  id: string;
  at: string;
  userId: string;
  step: string;
  tool: string | null;
  tokensIn: number;
  tokensOut: number;
  costUsd: number;
  durationMs: number;
  status: string;
  content: string | null;
}
export interface AuditFilters {
  userId: string;
  tool: string;
  from: string;
  to: string;
}
interface AuditPage {
  items: AuditEvent[];
  nextCursor: string | null;
}

export const emptyFilters: AuditFilters = { userId: '', tool: '', from: '', to: '' };

// The API wants date-times with a time zone: a day starts and ends in the browser zone, sent as UTC.
const startOfDay = (day: string) => new Date(`${day}T00:00:00`).toISOString();
const endOfDay = (day: string) => new Date(`${day}T23:59:59.999`).toISOString();

export function auditQuery(filters: AuditFilters, cursor: string | null) {
  const params = new URLSearchParams({ limit: '50' });
  if (filters.userId.trim()) params.set('userId', filters.userId.trim());
  if (filters.tool.trim()) params.set('tool', filters.tool.trim());
  if (filters.from) params.set('from', startOfDay(filters.from));
  if (filters.to) params.set('to', endOfDay(filters.to));
  if (cursor) params.set('cursor', cursor);
  return `/api/admin/audit?${params}`;
}

// The tenant is part of every key: a tenant switch never shows the data of the previous tenant.
export const useAudit = (tenantId: string, filters: AuditFilters) =>
  useInfiniteQuery({
    queryKey: ['admin', 'audit', tenantId, filters],
    queryFn: ({ pageParam }) => apiJson<AuditPage>(auditQuery(filters, pageParam)),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.nextCursor,
    retry: false,
  });

export interface Usage {
  granularity: 'day' | 'month';
  buckets: { date: string; tokens: number; costUsd: number }[];
  monthToDate: {
    tokens: number;
    costUsd: number;
    monthlyTokenCap: number | null;
    monthlyCostCapUsd: number | null;
    shareOfTokenCap: number | null;
    shareOfCostCap: number | null;
  };
}

export const useUsage = (tenantId: string, granularity: 'day' | 'month') =>
  useQuery({
    queryKey: ['admin', 'ai-usage', tenantId, granularity],
    queryFn: () => apiJson<Usage>(`/api/admin/ai-usage?granularity=${granularity}`),
    retry: false,
  });

export interface Caps {
  monthlyTokenCap: number | null;
  monthlyCostCapUsd: number | null;
}
export interface CapsStatus extends Caps {
  monthToDateTokens: number;
  monthToDateCostUsd: number;
  warning: boolean;
}

const CAPS = '/api/admin/ai-caps';
const capsKey = (tenantId: string) => ['admin', 'ai-caps', tenantId] as const;

export const useCaps = (tenantId: string) =>
  useQuery({ queryKey: capsKey(tenantId), queryFn: () => apiJson<CapsStatus>(CAPS), retry: false });

export class CapsRejected extends Error {}

export function useSaveCaps(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (caps: Caps) => {
      const response = await apiFetch(CAPS, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(caps),
      });
      if (response.status === 422) throw new CapsRejected();
      if (!response.ok) throw new ApiError(response.status, CAPS);
      return (await response.json()) as Caps;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: capsKey(tenantId) });
      // The share of the cap on the usage screen follows the new caps.
      void queryClient.invalidateQueries({ queryKey: ['admin', 'ai-usage', tenantId] });
    },
  });
}
