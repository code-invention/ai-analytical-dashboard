import { useQuery } from '@tanstack/react-query';
import { apiJson } from '@/api/client';

export type SourceId = 'moco' | 'teamos' | 'jira' | 'hubspot';
export type ConnectorStatus = 'not_connected' | 'connected' | 'sync_failed';
export type FirstImportState = 'none' | 'scheduled' | 'running' | 'succeeded' | 'failed';

export interface Connector {
  source: SourceId;
  status: ConnectorStatus;
  // The saved selection per source (Jira projects, the TeamOS projects database).
  filters?: Record<string, unknown>;
  paused: boolean;
  lastSuccessAt: string | null;
  lastRun: { status: string; message: string | null } | null;
  counts: Record<string, number>;
  firstImport: { state: FirstImportState; runAfter: string | null };
}

// The tenant is part of the key: a tenant switch never shows the cards of the previous tenant.
export const connectorsKey = (tenantId: string) => ['admin', 'connectors', tenantId] as const;

export const useConnectors = (tenantId: string) =>
  useQuery({
    queryKey: connectorsKey(tenantId),
    queryFn: () => apiJson<Connector[]>('/api/admin/connectors'),
    retry: false,
  });
