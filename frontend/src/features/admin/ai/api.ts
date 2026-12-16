import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export interface AuditEvent {
  id: string;
  at: string;
  userId: string;
  // The display name; null for a user without an account in this tenant.
  userName: string | null;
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
  // Empty, a step ("question"), or a step with one of its tools ("tool_call|get_metric").
  activity: string;
  from: string;
  to: string;
}
interface AuditPage {
  items: AuditEvent[];
  nextCursor: string | null;
}

export const emptyFilters: AuditFilters = { userId: '', activity: '', from: '', to: '' };
export const activityValue = (step: string, tool?: string) => (tool ? `${step}|${tool}` : step);

// The API wants date-times with a time zone: a day starts and ends in the browser zone, sent as UTC.
const startOfDay = (day: string) => new Date(`${day}T00:00:00`).toISOString();
const endOfDay = (day: string) => new Date(`${day}T23:59:59.999`).toISOString();

export function auditQuery(filters: AuditFilters, cursor: string | null) {
  const params = new URLSearchParams({ limit: '50' });
  if (filters.userId) params.set('userId', filters.userId);
  if (filters.activity) {
    const [step = '', ...tool] = filters.activity.split('|');
    params.set('step', step);
    if (tool.length) params.set('tool', tool.join('|'));
  }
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
    // The rows stay while a new filter loads: the table does not jump to a skeleton.
    placeholderData: keepPreviousData,
  });

export interface AuditFilterValues {
  users: { id: string; name: string | null }[];
  tools: { step: string; name: string }[];
}

// The users and tools that the log of the tenant holds: the options of the filter lists.
export const useAuditFilterValues = (tenantId: string) =>
  useQuery({
    queryKey: ['admin', 'audit-filters', tenantId],
    queryFn: () => apiJson<AuditFilterValues>('/api/admin/audit/filters'),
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
    // The month figures stay while the other grouping loads.
    placeholderData: keepPreviousData,
  });

export interface Caps {
  monthlyTokenCap: number | null;
  monthlyCostCapUsd: number | null;
}

const CAPS = '/api/admin/ai-caps';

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
    // The usage answer holds the caps: the meters and the dialog follow the new values.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'ai-usage', tenantId] }),
  });
}
