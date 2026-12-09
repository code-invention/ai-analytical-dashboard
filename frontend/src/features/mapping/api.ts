import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export { ApiError };

export interface Suggestion {
  id: string;
  entityType: 'client' | 'project';
  aiadRecord: { id: string; name: string };
  sourceRecord: { source: string; sourceId: string; name: string };
  confidence: number;
  reason: string;
}

export interface RegistryClient {
  id: string;
  name: string;
  links: { source: string; sourceId: string; name: string }[];
}
export interface UnlinkedRecord {
  source: string;
  sourceId: string;
  name: string;
}

const ROOT = ['mapping'] as const;
const SUGGESTIONS = [...ROOT, 'suggestions'] as const;
export type Entity = 'clients' | 'projects';
const REGISTRY = '/api/admin/registry/clients';
const registryOf = (entity: Entity) => `/api/admin/registry/${entity}`;

export const useRegistryClients = (entity: Entity = 'clients') =>
  useQuery({
    queryKey: [...ROOT, entity],
    queryFn: () => apiJson<RegistryClient[]>(registryOf(entity)),
    retry: false,
  });

export const useUnlinkedRecords = (entity: Entity = 'clients') =>
  useQuery({
    queryKey: [...ROOT, 'unlinked', entity],
    queryFn: () => apiJson<UnlinkedRecord[]>(`${registryOf(entity)}/unlinked-records`),
    retry: false,
  });

// A 409 carries a problem title: "Already linked" or "Name taken".
export class ConflictError extends ApiError {
  constructor(
    path: string,
    readonly reason: 'linked' | 'name',
  ) {
    super(409, path);
  }
}

export function useCreateClient(entity: Entity = 'clients') {
  const registry = registryOf(entity);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (record: UnlinkedRecord) => {
      const response = await apiFetch(registry, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: record.source, sourceId: record.sourceId }),
      });
      if (response.status === 409) {
        const problem = (await response.json().catch(() => ({}))) as { title?: string };
        throw new ConflictError(registry, problem.title === 'Name taken' ? 'name' : 'linked');
      }
      if (!response.ok) throw new ApiError(response.status, registry);
    },
    // A create moves a record between lists and queues new suggestions: reload all of them, also after a 409.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ROOT }),
  });
}

// A 404 carries a problem title: "Not found" (the client) or "Source record not found"; a 409 means "Already linked".
export class LinkError extends ApiError {
  constructor(
    status: number,
    path: string,
    readonly title?: string,
  ) {
    super(status, path);
  }
}

export function useLinkRecord(entity: Entity = 'clients') {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ clientId, record }: { clientId: string; record: UnlinkedRecord }) => {
      const path = `${registryOf(entity)}/${encodeURIComponent(clientId)}/links`;
      const response = await apiFetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: record.source, sourceId: record.sourceId }),
      });
      if (!response.ok) {
        const problem = (await response.json().catch(() => ({}))) as { title?: string };
        throw new LinkError(response.status, path, problem.title);
      }
    },
    // A link moves a record between the lists and queues new suggestions: reload all of them, also after a 404 or 409.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ROOT }),
  });
}

// The list holds client and project suggestions; each screen keeps its own type.
export const useSuggestions = (entity: Entity = 'clients') =>
  useQuery({
    queryKey: SUGGESTIONS,
    queryFn: () => apiJson<Suggestion[]>('/api/admin/link-suggestions'),
    select: (all) => all.filter((s) => s.entityType === (entity === 'clients' ? 'client' : 'project')),
    retry: false,
  });

export function useDecideSuggestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, action }: { id: string; action: 'confirm' | 'reject' }) => {
      const path = `/api/admin/link-suggestions/${encodeURIComponent(id)}/${action}`;
      const response = await apiFetch(path, { method: 'POST' });
      if (!response.ok) throw new ApiError(response.status, path);
    },
    // A confirm adds a link to a client: reload all lists. Also after a failure: a 409 or 404 means another Admin changed them.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ROOT }),
  });
}

// A rename or delete changes the clients, their links and their suggestions: reload all lists, also after a 404 or 409.
function useRegistryWrite<V>(request: (variables: V) => { path: string; init: RequestInit }) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (variables: V) => {
      const { path, init } = request(variables);
      const response = await apiFetch(path, init);
      if (!response.ok) throw new ApiError(response.status, path);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ROOT }),
  });
}

const clientPath = (id: string) => `${REGISTRY}/${encodeURIComponent(id)}`;

export const useRenameClient = () =>
  useRegistryWrite(({ id, name }: { id: string; name: string }) => ({
    path: clientPath(id),
    init: {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    },
  }));

export const useDeleteClient = () =>
  useRegistryWrite((id: string) => ({
    path: clientPath(id),
    init: { method: 'DELETE' },
  }));
