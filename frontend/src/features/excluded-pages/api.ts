import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch, apiJson } from '@/api/client';

export interface ExcludedPage {
  pageId: string;
  addedAt: string;
}

const BASE = '/api/admin/teamos/excluded-pages';
// The tenant is part of the key: a tenant switch never shows the list of the previous tenant.
export const excludedKey = (tenantId: string) => ['admin', 'excluded-pages', tenantId] as const;

export const useExcludedPages = (tenantId: string) =>
  useQuery({ queryKey: excludedKey(tenantId), queryFn: () => apiJson<ExcludedPage[]>(BASE), retry: false });

// Takes a Notion page URL or ID; null when it holds no 32-character page ID at its end.
export function parsePageId(input: string): string | null {
  const path = input.trim().split(/[?#]/)[0].replace(/\/+$/, '').replace(/-/g, '');
  const match = /[0-9a-f]{32}$/i.exec(path);
  return match ? match[0].toLowerCase() : null;
}

export function useExcludePage(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    // 201 = excluded and a reconcile job queued; 200 = already on the list.
    mutationFn: async (pageId: string) => {
      const response = await apiFetch(BASE, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pageId }),
      });
      if (!response.ok) throw new ApiError(response.status, BASE);
      return { already: response.status === 200 };
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: excludedKey(tenantId) }),
  });
}

export function useRemovePage(tenantId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (pageId: string) => {
      const path = `${BASE}/${pageId}`;
      const response = await apiFetch(path, { method: 'DELETE' });
      // 404: another Admin removed it first; the list refreshes either way.
      if (!response.ok && response.status !== 404) throw new ApiError(response.status, path);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: excludedKey(tenantId) }),
  });
}
