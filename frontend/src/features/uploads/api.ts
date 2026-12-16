import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export const COLUMN_TYPES = ['text', 'integer', 'number', 'date', 'boolean'] as const;
export type ColumnType = (typeof COLUMN_TYPES)[number];

export interface Upload {
  id: string;
  fileName: string;
  sizeBytes: number;
  status: string;
}

export interface ProposedColumn {
  index: number;
  header: string;
  name: string;
  type: ColumnType;
  neverStore?: boolean;
  warning?: string | null;
}

export interface MappingProposal {
  uploadId: string;
  status: 'received' | 'loaded';
  source?: 'model' | 'default';
  note?: string | null;
  columns: ProposedColumn[];
}

export interface ConfirmColumn {
  index: number;
  name?: string;
  type?: ColumnType;
  drop: boolean;
}

export interface MappingConfirmed {
  uploadId: string;
  status: 'loaded';
  datasetId: string;
  rows: number;
  fileDeleted: boolean;
  warnings: { index: number; warning: string }[];
}

export interface Dataset {
  id: string;
  name: string;
  uploadedAt: string;
  rowCount: number;
  columns?: { name: string; type: ColumnType }[];
}

// A failed call with its status and, for a 422, the problem detail and the per-field errors.
export class UploadError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string | null = null,
    readonly fields: { loc: string[]; msg: string }[] = [],
  ) {
    super(`Upload API ${status}`);
  }
}

async function failure(response: Response): Promise<UploadError> {
  let body: { detail?: unknown; errors?: { loc?: unknown[]; msg?: unknown }[] } = {};
  try {
    body = (await response.json()) as typeof body;
  } catch {
    // No JSON body: the status alone is enough.
  }
  const fields = (body.errors ?? []).map((e) => ({ loc: (e.loc ?? []).map(String), msg: String(e.msg ?? '') }));
  return new UploadError(response.status, typeof body.detail === 'string' ? body.detail : null, fields);
}

export const datasetsKey = ['datasets'] as const;
export const proposalKey = (uploadId: string) => ['uploads', uploadId, 'proposal'] as const;

export function useUploadFile() {
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append('file', file);
      const response = await apiFetch('/api/uploads', { method: 'POST', body: form });
      if (!response.ok) throw await failure(response);
      return (await response.json()) as Upload;
    },
  });
}

export function useProposal(uploadId: string) {
  return useQuery({
    queryKey: proposalKey(uploadId),
    queryFn: async () => {
      const response = await apiFetch(`/api/uploads/${encodeURIComponent(uploadId)}/mapping-proposal`);
      if (!response.ok) throw await failure(response);
      return (await response.json()) as MappingProposal;
    },
    retry: false,
    // The proposal can start a model call: never refetch it by itself.
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  });
}

export function useConfirmMapping(uploadId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (columns: ConfirmColumn[]) => {
      const response = await apiFetch(`/api/uploads/${encodeURIComponent(uploadId)}/mapping`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ columns }),
      });
      if (!response.ok) throw await failure(response);
      return (await response.json()) as MappingConfirmed;
    },
    onSuccess: () => client.invalidateQueries({ queryKey: datasetsKey }),
  });
}

export const useDatasets = (enabled = true) =>
  useQuery({
    queryKey: datasetsKey,
    queryFn: () => apiJson<Dataset[]>('/api/datasets'),
    enabled,
    retry: false,
  });

export { ApiError };
