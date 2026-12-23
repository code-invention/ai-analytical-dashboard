import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export type SourceId = 'moco' | 'teamos' | 'jira' | 'asana' | 'hubspot';
export type ConnectorStatus = 'not_connected' | 'connected' | 'sync_failed';
export type FirstImportState = 'none' | 'scheduled' | 'running' | 'succeeded' | 'failed';

export interface Connector {
  source: SourceId;
  // The scheduler queues sync runs for enabled sources only; the step 3 save turns a source on.
  enabled: boolean;
  status: ConnectorStatus;
  // The saved selection per source (Jira and Asana projects, the Notion projects database).
  filters?: Record<string, unknown>;
  // True only for Notion, when the server has the Notion sign-in settings (ADR-009).
  oauthAvailable?: boolean;
  // How the stored access was made; null when none is stored.
  accessKind?: 'api_key' | 'oauth' | null;
  paused: boolean;
  lastSuccessAt: string | null;
  lastRun: { status: string; message: string | null } | null;
  counts: Record<string, number>;
  firstImport: {
    state: FirstImportState;
    runAfter: string | null;
    endedAt?: string | null;
    counts?: Record<string, number>;
    // The cause of a failed first import, a fixed sentence; null in the other states (AIAD-527).
    message?: string | null;
  };
}

// The tenant is part of the key: a tenant switch never shows the cards of the previous tenant.
export const connectorsKey = (tenantId: string) => ['admin', 'connectors', tenantId] as const;

export const useConnectors = (tenantId: string) =>
  useQuery({
    queryKey: connectorsKey(tenantId),
    queryFn: () => apiJson<Connector[]>('/api/admin/connectors'),
    retry: false,
  });

export type ReviewSource = 'teamos' | 'hubspot';
export const isReviewSource = (value: string): value is ReviewSource => value === 'teamos' || value === 'hubspot';

export interface ReviewRecord {
  sourceId: string;
  name: string;
  group: string;
  selected: boolean;
  hint: { kind: 'lookalike'; name: string } | { kind: 'existing_client'; clientName: string } | null;
}

export const reviewKey = (tenantId: string, source: ReviewSource) =>
  ['admin', 'client-review', tenantId, source] as const;

export const useClientReview = (tenantId: string, source: ReviewSource, enabled = true) =>
  useQuery({
    queryKey: reviewKey(tenantId, source),
    queryFn: async () =>
      (await apiJson<{ records: ReviewRecord[] }>(`/api/admin/registry/clients/review?source=${source}`)).records,
    enabled,
    retry: false,
  });

// The API accepts at most 500 IDs per call (FromSourceBody.sourceIds).
export const CREATE_BATCH_SIZE = 500;

export class CreateClientsError extends Error {
  constructor(
    readonly status: number | null,
    readonly created: number,
    readonly unchanged: number,
  ) {
    super('Could not create the clients');
  }
}

export function useCreateClients(tenantId: string, source: ReviewSource) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (sourceIds: string[]) => {
      let created = 0;
      let unchanged = 0;
      for (let i = 0; i < sourceIds.length; i += CREATE_BATCH_SIZE) {
        try {
          const batch = await apiJson<{ created: number; unchanged: number }>('/api/admin/registry/clients/from-source', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source, sourceIds: sourceIds.slice(i, i + CREATE_BATCH_SIZE) }),
          });
          created += batch.created;
          unchanged += batch.unchanged;
        } catch (error) {
          throw new CreateClientsError(error instanceof ApiError ? error.status : null, created, unchanged);
        }
      }
      return { created, unchanged };
    },
    // Also after a failed batch: earlier batches already created clients.
    onSettled: () => queryClient.invalidateQueries({ queryKey: reviewKey(tenantId, source) }),
  });
}

// The run continues from its checkpoint (REQ-007).
export function useRetryImport(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (source: SourceId) => {
      const path = `/api/admin/connectors/${source}/sync`;
      const response = await apiFetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind: 'backfill' }),
      });
      if (!response.ok) throw new ApiError(response.status, path);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) }),
  });
}
