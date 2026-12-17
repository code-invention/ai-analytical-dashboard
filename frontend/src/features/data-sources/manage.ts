import { useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';
import type { SourceId } from './api';
import type { AccessTestResult } from './connect';
import { call } from './sync';

export interface SyncRun {
  id: string;
  kind: string;
  status: 'running' | 'success' | 'failed';
  startedAt: string;
  endedAt: string | null;
  message: string | null;
  recordsWritten: number;
}
export interface StoppedReconcile {
  runId: string;
  entities: Record<string, { stored: number; toDelete: number }>;
}

const base = (source: SourceId) => `/api/admin/connectors/${source}`;

export const useRuns = (tenantId: string, source: SourceId) =>
  useQuery({
    queryKey: ['admin', 'sync-runs', tenantId, source],
    queryFn: () => apiJson<SyncRun[]>(`/api/admin/sync-runs?source=${source}&limit=10`),
    retry: false,
  });

// The API answers 404 when the newest reconcile did not stop: that is "nothing to confirm", not an error.
export const useStopped = (tenantId: string, source: SourceId) =>
  useQuery({
    queryKey: ['admin', 'reconcile-stopped', tenantId, source],
    queryFn: async () => {
      const outcome = await call<StoppedReconcile>(`${base(source)}/reconcile/stopped`);
      if (outcome.ok) return outcome.data;
      if (outcome.status === 404) return null;
      throw new Error('stopped');
    },
    retry: false,
  });

export const testAccess = (source: SourceId) => call<AccessTestResult>(`${base(source)}/test`, { method: 'POST' });
export const pause = (source: SourceId) => call<unknown>(`${base(source)}/pause`, { method: 'POST' });
export const resume = (source: SourceId) => call<unknown>(`${base(source)}/resume`, { method: 'POST' });
// 204, or 200 with a warning when the provider can still list the AIAD connection (REQ-095).
export const removeAccess = (source: SourceId) => call<{ warning?: string }>(`${base(source)}/credentials`, { method: 'DELETE' });
export const confirmCleanup = (source: SourceId, runId: string) =>
  call<{ queued: boolean }>(`${base(source)}/reconcile/confirm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ runId }),
  });
