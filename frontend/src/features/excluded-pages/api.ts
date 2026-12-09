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

const PLAIN_ID = '[0-9a-f]{32}';
const DASHED_ID = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const WHOLE_ID = new RegExp(`^(?:${PLAIN_ID}|${DASHED_ID})$`, 'i');
// A title slug ("Some-Title-<id>") ends with the ID after a dash; the boundary refuses a longer hex run.
const SLUG_ID = new RegExp(`(?:^|-)(${PLAIN_ID}|${DASHED_ID})$`, 'i');

// Takes a Notion page URL or ID; null when it holds no valid page ID.
// A peek URL (`.../<databaseId>?v=<viewId>&p=<pageId>`) names the page in `p`, not in the path.
export function parsePageId(input: string): string | null {
  const [beforeHash] = input.trim().split('#');
  const [path, query = ''] = beforeHash.split('?');
  const peek = new URLSearchParams(query).get('p');
  if (peek !== null) return WHOLE_ID.test(peek) ? peek.replace(/-/g, '').toLowerCase() : null;
  const segment = path.replace(/\/+$/, '').split('/').pop() ?? '';
  const match = SLUG_ID.exec(segment);
  return match ? match[1].replace(/-/g, '').toLowerCase() : null;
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
